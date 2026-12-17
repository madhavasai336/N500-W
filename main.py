import os
import time
import logging
from io import StringIO

import pandas as pd
import requests
import yfinance as yf

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
CSV_URL = os.getenv("NIFTY500_CSV_URL", "https://www.niftyindices.com/Index_Constituent/ind_nifty500list.csv")


def get_symbols():
    r = requests.get(CSV_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(StringIO(r.text), engine="python", on_bad_lines="skip")
    col = next((c for c in df.columns if c.strip().lower() == "symbol"), None)
    if col is None:
        raise ValueError("NIFTY 500 CSV has no Symbol column")
    symbols = sorted({str(s).strip().upper() + ".NS" for s in df[col].dropna() if str(s).strip()})
    if len(symbols) < 400:
        raise ValueError(f"Only {len(symbols)} constituents loaded; stopping to avoid an incomplete scan ({len(symbols)}).")
    return symbols


def find_crossover(frame):
    frame = frame.dropna(subset=["High", "Low", "Close"]).copy()
    if len(frame) < 80:
        return None
    high, low, close = frame["High"], frame["Low"], frame["Close"]
    tenkan = (high.rolling(9).max() + low.rolling(9).min()) / 2
    kijun = (high.rolling(26).max() + low.rolling(26).min()) / 2
    span_a = ((tenkan + kijun) / 2).shift(26)
    span_b = ((high.rolling(52).max() + low.rolling(52).min()) / 2).shift(26)
    cloud_top = pd.concat([span_a.rename("a"), span_b.rename("b")], axis=1).max(axis=1)
    values = pd.DataFrame({"close": close, "span_a": span_a, "span_b": span_b, "cloud_top": cloud_top}).dropna()
    if len(values) < 2:
        return None
    prev, cur = values.iloc[-2], values.iloc[-1]
    if prev.close <= prev.cloud_top and cur.close > cur.cloud_top:
        return {"date": values.index[-1].strftime("%d-%b-%Y"), "close": cur.close,
                "span_a": cur.span_a, "span_b": cur.span_b, "cloud_top": cur.cloud_top}
    return None


def send_telegram(text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    r = requests.post(url, json={"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": True}, timeout=30)
    r.raise_for_status()
    body = r.json()
    if not body.get("ok"):
        raise RuntimeError(f"Telegram send failed: {body}")


def main():
    symbols = get_symbols()
    logging.info("Loaded %d NIFTY 500 symbols", len(symbols))
    matches, failed = [], []
    batch_size = 35
    for start in range(0, len(symbols), batch_size):
        batch = symbols[start:start + batch_size]
        try:
            data = yf.download(batch, period="5y", interval="1wk", group_by="ticker",
                               auto_adjust=False, progress=False, threads=True, timeout=35)
            for symbol in batch:
                try:
                    if isinstance(data.columns, pd.MultiIndex):
                        if symbol not in data.columns.get_level_values(0):
                            failed.append(symbol)
                            continue
                        stock = data[symbol]
                    else:
                        stock = data
                    signal = find_crossover(stock)
                    if signal:
                        matches.append((symbol.removesuffix(".NS"), signal))
                except Exception as exc:
                    logging.warning("%s: %s", symbol, exc)
                    failed.append(symbol)
        except Exception as exc:
            logging.warning("Batch %s failed: %s", batch[0], exc)
            failed.extend(batch)
        time.sleep(1.5)

    lines = ["📊 NIFTY 500 — WEEKLY ICHIMOKU ALERT", "Fresh weekly close crossover above cloud top",
             "Cloud top = higher of visible Leading Span A / B", "Scan scheduled: Friday 7:00 PM IST", ""]
    if matches:
        lines.append(f"✅ Fresh crossovers: {len(matches)}")
        for symbol, v in sorted(matches):
            lines += [f"🔔 {symbol}", f"Weekly close: {v['close']:.2f}",
                      f"Leading Span A: {v['span_a']:.2f}", f"Leading Span B: {v['span_b']:.2f}",
                      f"Cloud top: {v['cloud_top']:.2f}", f"Weekly candle: {v['date']}", ""]
    else:
        lines.append("No fresh weekly crossovers found this week.")
    if failed:
        lines += ["", f"⚠️ Data unavailable for {len(set(failed))} symbols; see GitHub Actions log."]

    chunk = ""
    for line in lines:
        addition = line + "\n"
        if len(chunk) + len(addition) > 3800:
            send_telegram(chunk.rstrip())
            chunk = "📊 NIFTY 500 — continued\n"
        chunk += addition
    if chunk.strip():
        send_telegram(chunk.rstrip())
    logging.info("Finished: %d matches, %d symbols with data issues", len(matches), len(set(failed)))


if __name__ == "__main__":
    main()
