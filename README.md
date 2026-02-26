# StandX Basis Points Order Manager

Automated trading bot for StandX Perps that maintains limit orders at a fixed distance (in basis points) from the current market price. The bot automatically cancels and replaces orders when price drifts outside the configured tolerance range.

## Features

- **Automatic Order Management**: Places limit orders at specified basis points from current price
- **Dual-Side Trading**: Can run Long and Short positions simultaneously (50/50 balance split)
- **Smart Rebalancing**: Automatically cancels and replaces orders when price moves outside tolerance range
- **Position Protection**: Immediately closes any accidentally filled positions with market orders
- **Leverage Support**: Configurable leverage up to 40x
- **Fixed or Dynamic Sizing**: Use fixed order quantity or calculate from available balance
- **Modern GUI**: Optional PySide6 graphical interface with real-time monitoring

## How It Works

1. **Order Placement**: Bot places limit order at N basis points from current price (default: 20 bp = 0.20%)
2. **ALO Mode**: Uses `time_in_force: alo` (Add Liquidity Only) - orders sit in book without immediate execution
3. **Auto-Rebalance**: If distance to price goes below MIN_BPS (too close) or above MAX_BPS (too far), orders are canceled and replaced at target distance
4. **Accidental Fill Protection**: If order executes, bot immediately closes position with market order (`reduce_only`)
5. **Balance Management**: Uses maximum available balance with configurable margin buffer

## Installation

### Prerequisites

- Python 3.10 or higher
- pip (Python package manager)

### Step 1: Clone or Download

Download this project to your local machine.

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

## Configuration

### Step 1: Create Environment File

Copy the example configuration file:

```bash
# Windows (Command Prompt)
copy config.example.env .env

# Windows (PowerShell)
Copy-Item config.example.env .env

# Linux/Mac
cp config.example.env .env
```

### Step 2: Get Your StandX API Credentials

#### Option A: API Token + Ed25519 Key (Recommended)

1. **Visit StandX**: Go to [https://standx.com](https://standx.com)

2. **Create Account / Login**: Sign up or log in to your StandX account

3. **Navigate to API Settings**:
   - Click on your profile icon (top right)
   - Select "API" or "API Keys" from dropdown menu
   - Or go directly to API management page

4. **Generate API Credentials**:
   - Click "Create New API Key" or similar button
   - Give your API key a descriptive name (e.g., "Trading Bot")
   - Set appropriate permissions (trading enabled)
   - Copy the **API Token** (JWT format, starts with `eyJ...`)
   - Copy the **Ed25519 Private Key** (Base58 format)

5. **Important Security Notes**:
   - ⚠️ **Never share your Ed25519 Private Key** with anyone
   - ⚠️ Store keys securely - they cannot be recovered if lost
   - ⚠️ Only give API keys trading permissions (not withdrawal)
   - ⚠️ Consider setting IP restrictions if available

#### Option B: BSC Wallet (Alternative)

If you prefer using your BSC wallet:

1. Export your BSC wallet private key from your wallet software
2. Add it to `.env` as `WALLET_PRIVATE_KEY=0x...`
3. Set `CHAIN=bsc` in `.env`

### Step 3: Configure Trading Parameters

Edit `.env` file with your preferred settings:

| Parameter | Description | Example |
|-----------|-------------|---------|
| `SYMBOL` | Trading pair | `XAU-USD`, `BTC-USD`, `ETH-USD` |
| `BASIS_POINTS` | Target distance from price (1 bp = 0.01%) | `20` = 0.20% |
| `MIN_BPS` | Rebalance if closer than this | `15` = 0.15% |
| `MAX_BPS` | Rebalance if farther than this | `30` = 0.30% |
| `DUAL_SIDE` | Trade both Long + Short | `true` or `false` |
| `ORDER_SIDE` | Single side when `DUAL_SIDE=false` | `buy` or `sell` |
| `LEVERAGE` | Leverage multiplier | `40` |
| `USE_MAX_BALANCE` | Use all available funds | `true` or `false` |
| `MARGIN_BUFFER` | Percentage of balance to use | `0.8` = 80% |
| `FIXED_ORDER_QTY` | Fixed order size (optional) | `0.03` for XAU |
| `PRICE_SOURCE` | Price feed source | `mid_price`, `last_price` |

## Usage

### Console Mode

Run the trading bot from command line:

```bash
python main.py
```

You will see real-time logs showing:
- Order placement confirmations
- Price updates and rebalance events
- Order cancellations
- Position fills and closures

### GUI Mode (Optional)

For a graphical interface with visual monitoring:

```bash
# Install PySide6 if not already installed
pip install PySide6

# Launch GUI
python app_gui.py
```

**GUI Features**:
- Trading pair selector (XAU, XAG, ETH, BTC)
- Basis points configuration
- Fixed quantity input
- Start/Stop buttons
- Real-time event log
- Points display (Maker, Perps, Trading, Total)

### Cancel All Orders

To manually cancel all open orders:

```bash
python cancel_all_orders.py
```

## Understanding Basis Points

**1 Basis Point (bp) = 0.01% = 0.0001**

Example with gold (XAU-USD) at $2650:
- **20 bp** = 0.20% = $5.30 away from current price
- **Buy order** placed at: $2650 - $5.30 = $2644.70
- **Sell order** placed at: $2650 + $5.30 = $2655.30

If price moves and distance becomes:
- **< 15 bp** (too close): Orders canceled and replaced at new 20 bp distance
- **> 30 bp** (too far): Orders canceled and replaced at new 20 bp distance

## Trading Strategy Tips

### Conservative Settings (Lower Risk)
```
BASIS_POINTS=30
MIN_BPS=25
MAX_BPS=40
LEVERAGE=20
MARGIN_BUFFER=0.7
```

### Aggressive Settings (Higher Frequency)
```
BASIS_POINTS=8
MIN_BPS=6
MAX_BPS=12
LEVERAGE=40
MARGIN_BUFFER=0.8
```

### Balanced Settings (Recommended Start)
```
BASIS_POINTS=20
MIN_BPS=15
MAX_BPS=30
LEVERAGE=40
MARGIN_BUFFER=0.8
DUAL_SIDE=true
```

## Important Security Practices

1. **Never commit `.env` to version control** - it's already in `.gitignore`
2. **Use API keys with trading-only permissions** - never withdrawal permissions
3. **Start with small amounts** - test thoroughly before scaling up
4. **Monitor regularly** - don't leave unattended for extended periods
5. **Set stop-losses** - manage your risk appropriately
6. **Keep software updated** - check for security patches

## Troubleshooting

### "Balance not enough" Error
- Reduce `LEVERAGE` or increase `MARGIN_BUFFER`
- Check your available balance on StandX
- Ensure no other positions are using margin

### "ALO rejected" Messages
- Bot automatically switches to GTC mode
- This is normal during high volatility
- Orders will still be placed correctly

### No Price Data
- Verify `SYMBOL` is correct and available on StandX
- Check your internet connection
- Try switching `PRICE_SOURCE` between `mid_price`, `mark_price`, `last_price`

### Orders Not Placing
- Verify API credentials are correct in `.env`
- Check StandX API status
- Ensure you have sufficient balance

## API Endpoints Used

This bot interacts with the following StandX APIs:

- `POST /api/new_order` - Create new orders
- `POST /api/cancel_order` - Cancel orders
- `GET /api/query_balance` - Check account balance
- `GET /api/query_open_orders` - Get open orders
- `GET /api/query_positions` - Get open positions
- `GET /api/query_symbol_info` - Get symbol specifications
- `GET /api/query_symbol_price` - Get current price
- `GET /api/query_position_config` - Get leverage settings
- `POST /api/change_leverage` - Update leverage
- `wss://perps.standx.com/ws-stream/v1` - WebSocket for real-time data
- `wss://perps.standx.com/ws-api/v1` - WebSocket for order responses

## Disclaimer

⚠️ **RISK WARNING**: Trading cryptocurrencies and derivatives involves substantial risk of loss and is not suitable for all investors. This software is provided "as is" without warranty of any kind.

- **Test thoroughly** with small amounts before committing significant capital
- **Never trade more than you can afford to lose**
- **Monitor your positions** regularly
- **Understand the risks** of leveraged trading
- Past performance does not guarantee future results

By using this software, you acknowledge that:
- You are solely responsible for your trading decisions
- You understand the risks involved in automated trading
- You have tested the software adequately before live trading

## Support

For StandX platform support:
- Website: [https://standx.com](https://standx.com)
- Documentation: Check StandX official docs

---

## 🎁 Join StandX with My Referral Link

**Sign up using my referral link and get started:**

### 👉 [https://standx.com/referral?code=R1xee](https://standx.com/referral?code=R1xee)

Using a referral code may provide benefits for both you and the referrer.

---

## Credits

This application was developed with assistance from artificial intelligence (AI). The developer assumes no liability for any errors, omissions, or issues arising from the use of this software. All trading decisions and risks are the sole responsibility of the user.

**AI-Assisted Development**: This project utilized AI tools for code generation, debugging, and optimization. While care has been taken to ensure correctness, users should verify functionality before live deployment.

**No Liability**: The developer shall not be held responsible for any financial losses, technical issues, or other damages resulting from the use of this software. Use at your own risk.

---

**Version**: 2.1  
**Last Updated**: February 2026  
**License**: For personal use only
