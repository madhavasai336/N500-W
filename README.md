# NIFTY 500 Ichimoku Weekly Telegram Alert

Scans the NIFTY 500 constituent list each Friday at 19:00 IST and sends Telegram alerts for fresh weekly close crossovers above the visible Ichimoku cloud top.

## Signal rules
- Ichimoku periods: 9 / 26 / 52.
- Visible cloud is calculated using Leading Span A and B shifted forward 26 weekly candles (equivalently, the current candle's visible cloud uses spans calculated 26 candles earlier).
- Cloud top = max(visible Span A, visible Span B).
- Fresh crossover: previous weekly close <= previous cloud top AND latest weekly close > latest cloud top.
- The scan is scheduled for Friday 19:00 IST (13:30 UTC). GitHub may start scheduled workflows a few minutes late.

## Setup
1. Create a bot with Telegram `@BotFather`; keep the token private.
2. Start your bot and send it a message. Get your numeric chat ID using `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`.
3. Upload all files in this project to your GitHub repository, keeping `.github/workflows/friday-scan.yml` in that exact folder.
4. In GitHub repository Settings → Secrets and variables → Actions → New repository secret, add:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
5. In Actions, enable workflows and manually run **NIFTY 500 Ichimoku Telegram Alert** once to test.

## Data notes
- Constituents are fetched from the NIFTY Indices CSV endpoint at run time.
- Weekly prices are fetched through Yahoo Finance (`yfinance`). Some symbols may occasionally be unavailable or delayed; such symbols are counted in the Telegram report and logs.
- This is a technical screening alert, not investment advice.
