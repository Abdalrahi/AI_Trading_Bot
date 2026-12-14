import os, time, csv, urllib.request, urllib.parse
from pathlib import Path
from dotenv import load_dotenv

env_file = Path(".env")
if env_file.exists():
    load_dotenv(dotenv_path=str(env_file))

TOKEN = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
CHAT_ID = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
LOG_PATH = Path("trades_log.csv")

def send_tg(text: str) -> None:
    if not TOKEN or not CHAT_ID:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID", flush=True)
        return
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=10):
            pass
    except Exception as e:
        print("TG error:", e, flush=True)

def main() -> None:
    send_tg("🟢 مراقب إشعارات البوت يعمل الآن ويراقب trades_log.csv")
    last_rows = 0
    if LOG_PATH.exists():
        with LOG_PATH.open("r", encoding="utf-8", newline="") as f:
            last_rows = max(0, sum(1 for _ in csv.reader(f)) - 1)

    print(f"Watching {LOG_PATH} (existing rows: {last_rows})", flush=True)
    while True:
        try:
            if LOG_PATH.exists():
                with LOG_PATH.open("r", encoding="utf-8", newline="") as f:
                    rows = list(csv.DictReader(f))
                if len(rows) > last_rows:
                    for r in rows[last_rows:]:
                        msg = (
                            f"📌 تحديث جديد من البوت\n"
                            f"الزوج: {r.get('symbol','')} ({r.get('timeframe','')})\n"
                            f"الإشارة: {r.get('signal','')} | الحالة: {r.get('status','')}\n"
                            f"الدخول: {r.get('entry','')} | الوقف: {r.get('stop_loss','')}\n"
                            f"الكمية: {r.get('qty','')} | السبب: {r.get('reason','')}"
                        )
                        send_tg(msg)
                        print("Sent alert for row:", len(rows), flush=True)
                    last_rows = len(rows)
        except Exception as e:
            print("Watch error:", e, flush=True)
        time.sleep(10)

if __name__ == "__main__":
    main()
