#!/usr/bin/env python3
"""
💸 MultiSend — Batch ETH & Token Distributor
Send ETH or ERC-20 tokens to hundreds of addresses in a single run.
"""

import json
import sys
import os
import time
from pathlib import Path
from datetime import datetime, timezone

# Lazy imports — only loaded when actually needed (send/check commands)
Web3 = None
Account = None

def _ensure_web3():
    global Web3, Account
    if Web3 is not None:
        return
    try:
        from web3 import Web3 as _Web3
        from web3.middleware import geth_poa_middleware as _poa
        from eth_account import Account as _Account
        Web3 = _Web3
        Account = _Account
    except ImportError:
        print("❌ Missing dependencies. Run: pip install web3 eth-account")
        sys.exit(1)


# ──────────────────────────────────────────────
# Chain Configurations
# ──────────────────────────────────────────────

CHAINS = {
    "ethereum": {
        "name": "Ethereum",
        "symbol": "ETH",
        "chain_id": 1,
        "rpc": "https://ethereum.publicnode.com",
        "explorer": "https://etherscan.io",
        "type": "eip1559",
    },
    "base": {
        "name": "Base",
        "symbol": "ETH",
        "chain_id": 8453,
        "rpc": "https://base.publicnode.com",
        "explorer": "https://basescan.org",
        "type": "eip1559",
    },
    "arbitrum": {
        "name": "Arbitrum",
        "symbol": "ETH",
        "chain_id": 42161,
        "rpc": "https://arbitrum-one.publicnode.com",
        "explorer": "https://arbiscan.io",
        "type": "eip1559",
    },
    "optimism": {
        "name": "Optimism",
        "symbol": "ETH",
        "chain_id": 10,
        "rpc": "https://optimism.publicnode.com",
        "explorer": "https://optimistic.etherscan.io",
        "type": "eip1559",
    },
    "polygon": {
        "name": "Polygon",
        "symbol": "POL",
        "chain_id": 137,
        "rpc": "https://polygon-bor.publicnode.com",
        "explorer": "https://polygonscan.com",
        "type": "legacy",
    },
    "bsc": {
        "name": "BSC",
        "symbol": "BNB",
        "chain_id": 56,
        "rpc": "https://bsc.publicnode.com",
        "explorer": "https://bscscan.com",
        "type": "legacy",
    },
    "avalanche": {
        "name": "Avalanche",
        "symbol": "AVAX",
        "chain_id": 43114,
        "rpc": "https://avalanche-c-chain.publicnode.com",
        "explorer": "https://snowtrace.io",
        "type": "eip1559",
    },
    "linea": {
        "name": "Linea",
        "symbol": "ETH",
        "chain_id": 59144,
        "rpc": "https://linea.drpc.org",
        "explorer": "https://lineascan.build",
        "type": "eip1559",
    },
    "scroll": {
        "name": "Scroll",
        "symbol": "ETH",
        "chain_id": 534352,
        "rpc": "https://scroll.drpc.org",
        "explorer": "https://scrollscan.com",
        "type": "eip1559",
    },
    "zksync": {
        "name": "zkSync",
        "symbol": "ETH",
        "chain_id": 324,
        "rpc": "https://zksync-era.drpc.org",
        "explorer": "https://explorer.zksync.io",
        "type": "eip1559",
    },
    "blast": {
        "name": "Blast",
        "symbol": "ETH",
        "chain_id": 81457,
        "rpc": "https://blast.drpc.org",
        "explorer": "https://blastscan.io",
        "type": "eip1559",
    },
    "sepolia": {
        "name": "Sepolia",
        "symbol": "ETH",
        "chain_id": 11155111,
        "rpc": "https://ethereum-sepolia.publicnode.com",
        "explorer": "https://sepolia.etherscan.io",
        "type": "eip1559",
        "testnet": True,
    },
}

# ──────────────────────────────────────────────
# Minimal ERC-20 ABI
# ──────────────────────────────────────────────

ERC20_ABI = json.loads('''[
    {"constant":true,"inputs":[],"name":"name","outputs":[{"name":"","type":"string"}],"type":"function"},
    {"constant":true,"inputs":[],"name":"symbol","outputs":[{"name":"","type":"string"}],"type":"function"},
    {"constant":true,"inputs":[],"name":"decimals","outputs":[{"name":"","type":"uint8"}],"type":"function"},
    {"constant":true,"inputs":[{"name":"_owner","type":"address"}],"name":"balanceOf","outputs":[{"name":"balance","type":"uint256"}],"type":"function"},
    {"constant":false,"inputs":[{"name":"_to","type":"address"},{"name":"_value","type":"uint256"}],"name":"transfer","outputs":[{"name":"","type":"bool"}],"type":"function"},
    {"constant":true,"inputs":[{"name":"_owner","type":"address"},{"name":"_spender","type":"address"}],"name":"allowance","outputs":[{"name":"","type":"uint256"}],"type":"function"}
]''')


# ──────────────────────────────────────────────
# Core Functions
# ──────────────────────────────────────────────


def connect(chain_id: str):
    """Connect to a chain via RPC."""
    _ensure_web3()
    config = CHAINS[chain_id]
    w3 = Web3(Web3.HTTPProvider(config["rpc"], request_kwargs={"timeout": 30}))

    # Inject PoA middleware for PoA chains
    if chain_id in ["bsc", "polygon"]:
        try:
            from web3.middleware import geth_poa_middleware
            w3.middleware_onion.inject(geth_poa_middleware, layer=0)
        except Exception:
            pass

    if not w3.is_connected():
        raise ConnectionError(f"Failed to connect to {config['name']} ({config['rpc']})")

    return w3


def load_recipients(filepath: str) -> list[dict]:
    """
    Load recipients from file. Supported formats:

    CSV: address,amount
    Plain: address amount (space-separated)
    JSON: [{"address": "0x...", "amount": "0.1"}, ...]
    Address-only: one address per line (requires --amount flag)
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {filepath}")

    content = path.read_text().strip()
    recipients = []

    # Try JSON first
    if content.startswith("["):
        try:
            data = json.loads(content)
            for item in data:
                addr = item.get("address", item.get("to", "")).strip()
                amount = float(item.get("amount", item.get("value", 0)))
                if addr:
                    recipients.append({"address": addr, "amount": amount})
            return recipients
        except json.JSONDecodeError:
            pass

    # CSV / Plain text
    for line_num, line in enumerate(content.split("\n"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        # Skip header row
        if line.lower().startswith("address"):
            continue

        # Try comma-separated (CSV)
        if "," in line:
            parts = line.split(",")
        else:
            parts = line.split()

        if len(parts) >= 2:
            addr = parts[0].strip()
            try:
                amount = float(parts[1].strip())
            except ValueError:
                print(f"  ⚠️ Line {line_num}: invalid amount '{parts[1]}', skipping")
                continue
            recipients.append({"address": addr, "amount": amount})
        elif len(parts) == 1:
            addr = parts[0].strip()
            if addr.startswith("0x"):
                recipients.append({"address": addr, "amount": 0})  # amount from --amount flag
            else:
                print(f"  ⚠️ Line {line_num}: invalid address '{addr}', skipping")

    return recipients


def validate_address(addr: str) -> str:
    """Validate and checksum an Ethereum address."""
    _ensure_web3()
    try:
        return Web3.to_checksum_address(addr)
    except Exception:
        raise ValueError(f"Invalid address: {addr}")


def get_eth_balance(w3, address: str) -> float:
    """Get ETH/native balance."""
    balance_wei = w3.eth.get_balance(address)
    return float(w3.from_wei(balance_wei, "ether"))


def get_token_info(w3, token_address: str) -> dict:
    """Get ERC-20 token info."""
    _ensure_web3()
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address),
        abi=ERC20_ABI,
    )
    return {
        "name": contract.functions.name().call(),
        "symbol": contract.functions.symbol().call(),
        "decimals": contract.functions.decimals().call(),
    }


def get_token_balance(w3, token_address: str, wallet: str) -> int:
    """Get ERC-20 token balance in raw units."""
    _ensure_web3()
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_address),
        abi=ERC20_ABI,
    )
    return contract.functions.balanceOf(Web3.to_checksum_address(wallet)).call()


def estimate_gas_price(w3: Web3, chain_config: dict) -> dict:
    """Estimate gas price (EIP-1559 or legacy)."""
    try:
        latest_block = w3.eth.get_block("latest")
        base_fee = latest_block.get("baseFeePerGas")

        if base_fee and chain_config.get("type") == "eip1559":
            priority = w3.to_wei(1.5, "gwei")
            max_fee = int(base_fee * 1.25) + priority
            return {
                "type": "eip1559",
                "maxFeePerGas": max_fee,
                "maxPriorityFeePerGas": priority,
                "baseFee": base_fee,
            }
        else:
            gas_price = w3.eth.gas_price
            return {"type": "legacy", "gasPrice": int(gas_price * 1.1)}
    except Exception:
        gas_price = w3.eth.gas_price
        return {"type": "legacy", "gasPrice": int(gas_price * 1.1)}


def build_send_eth_tx(w3: Web3, from_addr: str, to_addr: str, amount_wei: int, gas_info: dict, nonce: int) -> dict:
    """Build an ETH transfer transaction."""
    tx = {
        "from": from_addr,
        "to": to_addr,
        "value": amount_wei,
        "nonce": nonce,
        "chainId": w3.eth.chain_id,
    }

    gas = w3.eth.estimate_gas(tx)
    tx["gas"] = int(gas * 1.2)  # 20% buffer

    if gas_info["type"] == "eip1559":
        tx["maxFeePerGas"] = gas_info["maxFeePerGas"]
        tx["maxPriorityFeePerGas"] = gas_info["maxPriorityFeePerGas"]
        tx["type"] = 2
    else:
        tx["gasPrice"] = gas_info["gasPrice"]

    return tx


def build_send_token_tx(w3: Web3, from_addr: str, to_addr: str, amount_raw: int, token_addr: str, gas_info: dict, nonce: int) -> dict:
    """Build an ERC-20 transfer transaction."""
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(token_addr),
        abi=ERC20_ABI,
    )

    tx = contract.functions.transfer(
        Web3.to_checksum_address(to_addr),
        amount_raw,
    ).build_transaction({
        "from": from_addr,
        "nonce": nonce,
        "chainId": w3.eth.chain_id,
    })

    gas = w3.eth.estimate_gas(tx)
    tx["gas"] = int(gas * 1.2)

    if gas_info["type"] == "eip1559":
        tx["maxFeePerGas"] = gas_info["maxFeePerGas"]
        tx["maxPriorityFeePerGas"] = gas_info["maxPriorityFeePerGas"]
        tx["type"] = 2
    else:
        tx["gasPrice"] = gas_info["gasPrice"]

    return tx


def sign_and_send(w3: Web3, tx: dict, private_key: str) -> dict:
    """Sign and send a transaction."""
    signed = w3.eth.account.sign_transaction(tx, private_key)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    return {"tx_hash": tx_hash.hex(), "nonce": tx["nonce"]}


def wait_for_receipt(w3: Web3, tx_hash: str, timeout: int = 120) -> dict:
    """Wait for transaction receipt."""
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=timeout)
    return {
        "status": receipt["status"],
        "gas_used": receipt["gasUsed"],
        "block": receipt["blockNumber"],
        "effective_gas_price": receipt.get("effectiveGasPrice", 0),
    }


# ──────────────────────────────────────────────
# MultiSend Engine
# ──────────────────────────────────────────────


def multisend(
    chain_id: str,
    private_key: str,
    recipients: list[dict],
    token_address: str | None = None,
    amount_override: float | None = None,
    delay: float = 2.0,
    dry_run: bool = False,
    batch_size: int = 1,
    confirm: bool = True,
    gas_multiplier: float = 1.2,
    max_retries: int = 3,
) -> dict:
    """
    Send ETH or tokens to multiple recipients.

    Args:
        chain_id: Chain identifier (ethereum, base, etc.)
        private_key: Sender's private key
        recipients: List of {"address": str, "amount": float}
        token_address: ERC-20 token address (None = send native ETH)
        amount_override: Override amount for all recipients
        delay: Seconds between transactions
        dry_run: If True, simulate only
        batch_size: Number of txs before waiting for confirmation
        confirm: If True, wait for each batch to confirm
        gas_multiplier: Gas limit multiplier
        max_retries: Max retries on failure

    Returns:
        Summary dict with results
    """
    _ensure_web3()
    config = CHAINS[chain_id]
    w3 = connect(chain_id)
    account = Account.from_key(private_key)
    sender = account.address

    print(f"\n{'='*60}")
    print(f"  💸 MultiSend — {config['name']}")
    print(f"{'='*60}")
    print(f"  From:    {sender}")
    print(f"  Token:   {'Native ' + config['symbol'] if not token_address else token_address}")
    print(f"  Recipients: {len(recipients)}")
    print(f"  Mode:   {'🔍 DRY RUN' if dry_run else '🚀 LIVE'}")
    print()

    # Validate addresses
    validated = []
    for r in recipients:
        try:
            addr = validate_address(r["address"])
            amount = amount_override if amount_override is not None else r["amount"]
            if amount <= 0:
                print(f"  ⚠️ Skipping {addr}: amount = 0")
                continue
            validated.append({"address": addr, "amount": amount})
        except ValueError as e:
            print(f"  ⚠️ {e}")

    if not validated:
        return {"error": "No valid recipients"}

    print(f"  ✅ {len(validated)} valid recipients")

    # Get sender balance
    eth_balance = get_eth_balance(w3, sender)
    print(f"  💰 Balance: {eth_balance:.6f} {config['symbol']}")

    token_info = None
    token_balance = 0
    token_contract = None

    if token_address:
        token_info = get_token_info(w3, token_address)
        token_balance = get_token_balance(w3, token_address, sender)
        decimals = token_info["decimals"]
        token_contract = w3.eth.contract(
            address=Web3.to_checksum_address(token_address),
            abi=ERC20_ABI,
        )
        print(f"  🪙 Token: {token_info['name']} ({token_info['symbol']})")
        print(f"  🪙 Balance: {token_balance / 10**decimals:.{min(decimals, 8)}f} {token_info['symbol']}")

    # Calculate totals
    gas_info = estimate_gas_price(w3, config)
    nonce = w3.eth.get_transaction_count(sender)

    if token_address:
        total_amount = sum(r["amount"] for r in validated)
        total_raw = int(total_amount * 10**decimals)
        if total_raw > token_balance:
            return {"error": f"Insufficient {token_info['symbol']} balance: need {total_amount}, have {token_balance / 10**decimals}"}
    else:
        total_amount = sum(r["amount"] for r in validated)
        est_gas_eth = len(validated) * 21000 * gas_info.get("gasPrice", gas_info.get("maxFeePerGas", 0)) / 1e18
        if total_amount + est_gas_eth > eth_balance:
            return {"error": f"Insufficient ETH: need {total_amount + est_gas_eth:.6f}, have {eth_balance:.6f}"}

    print(f"\n  📤 Sending {total_amount} {'to' if not token_address else token_info['symbol'] + ' to'} {len(validated)} addresses")
    print(f"  ⛽ Gas: {gas_info['type']} | Nonce start: {nonce}")

    if dry_run:
        print(f"\n  {'─'*50}")
        print(f"  🔍 DRY RUN — Transactions that would be sent:")
        for i, r in enumerate(validated[:20]):
            print(f"     [{i+1}] {r['address'][:10]}...{r['address'][-6:]} ← {r['amount']}")
        if len(validated) > 20:
            print(f"     ... and {len(validated) - 20} more")
        print(f"  {'─'*50}\n")
        return {"dry_run": True, "recipients": len(validated), "total": total_amount}

    if confirm:
        ans = input(f"\n  ⚠️ Send {total_amount} to {len(validated)} addresses? (y/n): ").strip().lower()
        if ans != "y":
            return {"cancelled": True}

    # Execute sends
    results = []
    success = 0
    failed = 0

    print(f"\n  {'─'*50}")
    for i, r in enumerate(validated):
        addr = r["address"]
        amount = r["amount"]

        for attempt in range(max_retries):
            try:
                if token_address:
                    amount_raw = int(amount * 10**decimals)
                    tx = build_send_token_tx(w3, sender, addr, amount_raw, token_address, gas_info, nonce)
                else:
                    amount_wei = w3.to_wei(amount, "ether")
                    tx = build_send_eth_tx(w3, sender, addr, amount_wei, gas_info, nonce)

                if dry_run:
                    print(f"  [{i+1}/{len(validated)}] 🔍 {addr[:10]}... ← {amount} (dry)")
                    results.append({"address": addr, "amount": amount, "status": "dry_run"})
                    success += 1
                    break

                tx_result = sign_and_send(w3, tx, private_key)
                tx_hash = tx_result["tx_hash"]
                print(f"  [{i+1}/{len(validated)}] 📤 {addr[:10]}...{addr[-6:]} ← {amount} | tx: {tx_hash[:16]}...")

                if confirm:
                    receipt = wait_for_receipt(w3, tx_hash)
                    status = "✅" if receipt["status"] == 1 else "❌"
                    gas_cost = receipt["gas_used"] * receipt["effective_gas_price"] / 1e18
                    print(f"           {status} Block {receipt['block']} | Gas: {receipt['gas_used']} ({gas_cost:.6f} {config['symbol']})")
                    results.append({
                        "address": addr,
                        "amount": amount,
                        "tx_hash": tx_hash,
                        "status": "success" if receipt["status"] == 1 else "reverted",
                        "gas_used": receipt["gas_used"],
                        "block": receipt["block"],
                    })
                else:
                    results.append({
                        "address": addr,
                        "amount": amount,
                        "tx_hash": tx_hash,
                        "status": "pending",
                    })

                success += 1
                nonce += 1
                break

            except Exception as e:
                error_msg = str(e)[:100]
                if attempt < max_retries - 1:
                    print(f"  [{i+1}/{len(validated)}] ⚠️ Retry {attempt+1}: {error_msg}")
                    time.sleep(3)
                    # Refresh gas price on retry
                    gas_info = estimate_gas_price(w3, config)
                    nonce = w3.eth.get_transaction_count(sender)
                else:
                    print(f"  [{i+1}/{len(validated)}] ❌ Failed: {error_msg}")
                    results.append({
                        "address": addr,
                        "amount": amount,
                        "status": "failed",
                        "error": error_msg,
                    })
                    failed += 1
                    nonce += 1

        if delay > 0 and i < len(validated) - 1:
            time.sleep(delay)

    # Summary
    print(f"\n{'='*60}")
    print(f"  📊 MultiSend Summary")
    print(f"{'='*60}")
    print(f"  Chain:      {config['name']}")
    print(f"  Token:      {'Native ' + config['symbol'] if not token_address else token_info['symbol']}")
    print(f"  Total:      {total_amount}")
    print(f"  Success:    {success}")
    print(f"  Failed:     {failed}")
    print(f"  Recipients: {len(validated)}")

    if failed > 0:
        print(f"\n  ❌ Failed addresses:")
        for r in results:
            if r["status"] == "failed":
                print(f"     {r['address']} — {r.get('error', 'unknown')}")

    print()

    # Save results
    report = {
        "chain": chain_id,
        "token": token_address or "native",
        "sender": sender,
        "total": total_amount,
        "success": success,
        "failed": failed,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "transactions": results,
    }

    report_file = f"multisend_report_{chain_id}_{int(time.time())}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)
    print(f"  📄 Report saved: {report_file}\n")

    return report


# ──────────────────────────────────────────────
# Utilities
# ──────────────────────────────────────────────


def check_balances(chain_id: str, addresses_file: str, token_address: str | None = None):
    """Check balances for a list of addresses."""
    _ensure_web3()
    config = CHAINS[chain_id]
    w3 = connect(chain_id)
    recipients = load_recipients(addresses_file)

    print(f"\n{'='*60}")
    print(f"  💰 Balance Check — {config['name']}")
    print(f"{'='*60}\n")

    total = 0
    for r in recipients:
        addr = validate_address(r["address"])
        if token_address:
            info = get_token_info(w3, token_address)
            bal = get_token_balance(w3, token_address, addr) / 10**info["decimals"]
            symbol = info["symbol"]
        else:
            bal = get_eth_balance(w3, addr)
            symbol = config["symbol"]

        total += bal
        print(f"  {addr[:10]}...{addr[-6:]}  {bal:.6f} {symbol}")

    print(f"\n  📊 Total: {total:.6f} {symbol} across {len(recipients)} addresses\n")


def generate_template(filepath: str = "recipients.csv", count: int = 10):
    """Generate a template recipients file."""
    lines = ["address,amount"]
    for i in range(count):
        lines.append(f"0x{'0'*38}{i:02d},0.01")

    Path(filepath).write_text("\n".join(lines) + "\n")
    print(f"\n  📝 Template saved: {filepath}")
    print(f"     {count} rows, format: address,amount\n")


def from_json_addresses(filepath: str, amount: float, output: str = "recipients.csv"):
    """Convert a JSON address list to CSV format."""
    with open(filepath) as f:
        data = json.load(f)

    lines = ["address,amount"]
    for item in data:
        addr = item if isinstance(item, str) else item.get("address", "")
        if addr:
            lines.append(f"{addr},{amount}")

    Path(output).write_text("\n".join(lines) + "\n")
    print(f"\n  ✅ Converted {len(data)} addresses → {output}\n")


# ──────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────


def print_help():
    print("""
💸 MultiSend v1.0 — Batch ETH & Token Distributor

USAGE:
  python multisend.py <command> [options]

COMMANDS:
  send    Send ETH or tokens to multiple recipients
  check   Check balances for a list of addresses
  template Generate a template recipients file
  convert Convert JSON address list to CSV
  chains  List all supported chains

SEND OPTIONS:
  --chain <name>       Chain to use (default: ethereum)
  --key <private_key>  Sender private key (or set PRIVATE_KEY env var)
  --file <path>        Recipients file (CSV, plain text, or JSON)
  --token <address>    ERC-20 token address (omit for native ETH)
  --amount <float>     Override amount for all recipients
  --delay <seconds>    Delay between txs (default: 2.0)
  --batch <int>        Batch size (default: 1)
  --dry-run            Simulate without sending
  --no-confirm         Skip confirmation prompt

EXAMPLES:
  # Send 0.01 ETH to addresses in file
  python multisend.py send --chain base --key 0x... --file recipients.csv

  # Send 100 USDC to addresses
  python multisend.py send --chain ethereum --file recipients.csv --token 0xA0b8... --amount 100

  # Dry run (simulate)
  python multisend.py send --chain bsc --file recipients.csv --dry-run

  # Check balances
  python multisend.py check --chain ethereum --file addresses.txt

  # Generate template
  python multisend.py template --count 50

RECIPIENT FILE FORMATS:
  CSV:      address,amount
  Plain:    address amount (space-separated)
  JSON:     [{"address": "0x...", "amount": "0.1"}, ...]
  List:     one address per line (requires --amount flag)

SUPPORTED CHAINS:
  ethereum, base, arbitrum, optimism, polygon, bsc,
  avalanche, linea, scroll, zksync, blast, sepolia
""")


def main():
    args = sys.argv[1:]

    if not args or args[0] == "help":
        print_help()
        return

    command = args[0]

    # Parse flags
    flags = {}
    i = 1
    while i < len(args):
        if args[i].startswith("--"):
            key = args[i][2:].replace("-", "_")
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                flags[key] = args[i + 1]
                i += 2
            else:
                flags[key] = True
                i += 1
        else:
            i += 1

    if command == "chains":
        print(f"\n  🌐 Supported Chains ({len(CHAINS)}):\n")
        for cid, config in CHAINS.items():
            testnet = " (testnet)" if config.get("testnet") else ""
            print(f"  {config['name']:<15} {cid:<15} Chain ID: {config['chain_id']}{testnet}")
        print()
        return

    if command == "template":
        count = int(flags.get("count", 10))
        filepath = flags.get("file", "recipients.csv")
        generate_template(filepath, count)
        return

    if command == "convert":
        filepath = flags.get("file") or (args[1] if len(args) > 1 else None)
        if not filepath:
            print("  ❌ --file required")
            return
        amount = float(flags.get("amount", 0.01))
        output = flags.get("output", "recipients.csv")
        from_json_addresses(filepath, amount, output)
        return

    if command == "check":
        chain = flags.get("chain", "ethereum")
        filepath = flags.get("file")
        token = flags.get("token")
        if not filepath:
            print("  ❌ --file required")
            return
        check_balances(chain, filepath, token)
        return

    if command == "send":
        chain = flags.get("chain", "ethereum")
        key = flags.get("key") or os.environ.get("PRIVATE_KEY")
        filepath = flags.get("file")
        token = flags.get("token")
        amount = float(flags["amount"]) if "amount" in flags else None
        delay = float(flags.get("delay", 2.0))
        dry_run = flags.get("dry_run", False)
        no_confirm = flags.get("no_confirm", False)

        if chain not in CHAINS:
            print(f"  ❌ Unknown chain: {chain}")
            return
        if not key:
            print("  ❌ Private key required (--key or PRIVATE_KEY env)")
            return
        if not filepath:
            print("  ❌ --file required")
            return

        recipients = load_recipients(filepath)
        if not recipients:
            print("  ❌ No recipients found in file")
            return

        multisend(
            chain_id=chain,
            private_key=key,
            recipients=recipients,
            token_address=token,
            amount_override=amount,
            delay=delay,
            dry_run=dry_run,
            confirm=not no_confirm,
        )
        return

    print(f"  ❌ Unknown command: {command}")
    print_help()


if __name__ == "__main__":
    main()
