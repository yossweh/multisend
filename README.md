# 💸 MultiSend

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)

> Batch send ETH or ERC-20 tokens to hundreds of addresses in a single run across 12 EVM chains.

## 🎯 What Is This?

MultiSend distributes cryptocurrency to multiple recipients efficiently. Instead of sending transactions one by one, this tool automates the entire process:

- **Airdrop Distribution** — Send tokens to 100+ wallets in one session
- **Team Payments** — Pay contributors or bounty hunters in batch
- **Testnet Seeding** — Distribute testnet ETH to multiple wallets
- **Portfolio Rebalancing** — Move assets across your own wallets

## 🤔 Who Needs This?

- **Project teams** distributing airdrop or community rewards
- **DAOs** executing batch payments to members
- **Airdrop farmers** seeding wallets with gas funds
- **Developers** deploying to testnets with multiple accounts
- **Anyone** who needs to send crypto to many addresses

## ⚡ Features

- 💸 **Batch ETH transfers** — send native tokens to hundreds of addresses
- 🪙 **Batch ERC-20 transfers** — distribute any token (USDC, USDT, custom)
- 📁 **Flexible input** — CSV, plain text, JSON, or address-only lists
- 🌐 **12 chains**: Ethereum, Base, Arbitrum, Optimism, Polygon, BSC, Avalanche, Linea, Scroll, zkSync, Blast, Sepolia
- 🔍 **Dry run mode** — simulate before sending real funds
- ⛽ **Smart gas** — EIP-1559 support with automatic estimation
- 🔄 **Auto-retry** — retries failed transactions with fresh gas
- 💰 **Balance checks** — verify sender funds before sending
- 📊 **JSON reports** — detailed transaction logs with status
- 🛡️ **Nonce management** — sequential nonce tracking prevents conflicts

## 📦 Installation

```bash
git clone https://github.com/yossweh/multisend.git
cd multisend
pip install -r requirements.txt
```

## 🚀 Quick Start

```bash
# Generate a template recipients file
python multisend.py template --count 50

# Edit recipients.csv with real addresses and amounts

# Dry run (simulate, no real transactions)
python multisend.py send --chain base --key 0x... --file recipients.csv --dry-run

# Send ETH to all recipients
python multisend.py send --chain base --key 0x... --file recipients.csv

# Send 100 USDC to all recipients
python multisend.py send --chain ethereum --key 0x... --file recipients.csv \
  --token 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48 --amount 100

# Check balances of recipient addresses
python multisend.py check --chain ethereum --file recipients.csv
```

## 📁 Recipient File Formats

**CSV** (recommended):
```
address,amount
0x1234...abcd,0.01
0x5678...efgh,0.02
```

**Plain text** (space-separated):
```
0x1234...abcd 0.01
0x5678...efgh 0.02
```

**JSON**:
```json
[
  {"address": "0x1234...abcd", "amount": 0.01},
  {"address": "0x5678...efgh", "amount": 0.02}
]
```

**Address-only** (with `--amount` flag):
```
0x1234...abcd
0x5678...efgh
```

## 💰 Supported Transaction Types

| Type | Gas per Tx | Description |
|------|-----------|-------------|
| ETH Transfer | ~21,000 | Native token transfer |
| ERC-20 Transfer | ~65,000 | Token transfer (USDC, USDT, etc.) |

## 📊 Sample Output

```
============================================================
  💸 MultiSend — Base
============================================================
  From:    0x47ac...8188
  Token:   Native ETH
  Recipients: 51
  Mode:   🚀 LIVE

  ✅ 51 valid recipients
  💰 Balance: 0.050000 ETH

  📤 Sending 0.051 to 51 addresses
  ⛽ Gas: eip1559 | Nonce start: 42

  ──────────────────────────────────────────────────────
  [1/51] 📤 0x1234...abcd ← 0.001 | tx: 0xabcd1234...
         ✅ Block 12345678 | Gas: 21000 (0.000042 ETH)
  [2/51] 📤 0x5678...efgh ← 0.001 | tx: 0xefgh5678...
         ✅ Block 12345679 | Gas: 21000 (0.000042 ETH)
  ...

============================================================
  📊 MultiSend Summary
============================================================
  Chain:      Base
  Token:      Native ETH
  Total:      0.051
  Success:    51
  Failed:     0
  Recipients: 51
```

## ⚠️ Security

- **Never share your private key** — use environment variables or secure key management
- **Always dry run first** — use `--dry-run` to verify before sending real funds
- **Check recipient addresses** — double-check your file before execution
- **Gas budget** — ensure sufficient balance for amounts + gas fees

## 📁 Project Structure

```
multisend/
├── multisend.py        # Main distribution engine (600+ lines)
├── requirements.txt    # Python dependencies
├── .gitignore          # Git ignore rules
├── LICENSE             # MIT License
└── README.md           # This file
```

## 📜 License

MIT License — free to use, modify, and distribute.
