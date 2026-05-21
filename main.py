import os
import time
import requests
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHAT_ID   = os.environ.get("CHAT_ID", "")
TLS_URL   = os.environ.get(
    "TLS_URL",
    "https://visas-de.tlscontact.com/workflow/appointment-booking/kgOSH2de/4414306"
)
INTERVAL  = int(os.environ.get("INTERVAL_SECONDS", "60"))

NO_SLOT_PHRASES = [
    "нет доступных слотов",
    "no available slots",
    "keine verfügbaren",
    "We currently have no slots",
    "no slots available",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}


def send_telegram(text: str) -> bool:
    if not BOT_TOKEN or not CHAT_ID:
        log.warning("BOT_TOKEN или CHAT_ID не заданы!")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    try:
        r = requests.post(url, json=payload, timeout=10)
        data = r.json()
        if data.get("ok"):
            log.info("✅ Telegram уведомление отправлено")
            return True
        else:
            log.error(f"Telegram error: {data}")
            return False
    except Exception as e:
        log.error(f"Ошибка отправки в Telegram: {e}")
        return False


def check_slots() -> bool:
    """Возвращает True если слоты появились."""
    try:
        r = requests.get(TLS_URL, headers=HEADERS, timeout=20)
        html = r.text
        for phrase in NO_SLOT_PHRASES:
            if phrase.lower() in html.lower():
                return False
        if len(html) < 1000:
            log.warning("Страница слишком короткая — возможно блокировка")
            return False
        return True
    except Exception as e:
        log.error(f"Ошибка запроса: {e}")
        return False


def main():
    log.info("=" * 50)
    log.info("🚀 TLScontact монитор запущен")
    log.info(f"URL: {TLS_URL}")
    log.info(f"Интервал: {INTERVAL} сек")
    log.info("=" * 50)

    send_telegram(
        "🤖 <b>Монитор TLScontact запущен!</b>\n\n"
        f"Слежу за: <a href='{TLS_URL}'>страницей записи</a>\n"
        f"Интервал проверки: каждые {INTERVAL} секунд\n\n"
        "Пришлю сообщение как только появятся слоты 👀"
    )

    check_num = 0
    alerted = False

    while True:
        check_num += 1
        now = datetime.now().strftime("%H:%M:%S")
        log.info(f"Проверка #{check_num} [{now}]...")

        slots_found = check_slots()

        if slots_found:
            if not alerted:
                log.info("🎉 СЛОТЫ НАЙДЕНЫ!")
                send_telegram(
                    "🎉 <b>СЛОТЫ ПОЯВИЛИСЬ!</b>\n\n"
                    "На сайте TLScontact (Германия из Бишкека) "
                    "появилось свободное время для записи!\n\n"
                    f"👉 <a href='{TLS_URL}'>ЗАПИСАТЬСЯ СЕЙЧАС</a>\n\n"
                    f"⏰ {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n\n"
                    "⚡ Поторопитесь — слоты быстро разбирают!"
                )
                alerted = True
            else:
                log.info("Слоты всё ещё есть (уведомление уже отправлено)")
        else:
            log.info("Слотов нет — следующая проверка через %d сек", INTERVAL)
            if alerted:
                alerted = False
                log.info("Слоты снова исчезли, сброс флага")

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
