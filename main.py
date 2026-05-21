import os
import time
import requests
import logging
from datetime import datetime, timedelta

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


def get_remaining_may_dates():
    """Генерирует список конкретных дат до конца мая в разных форматах, которые могут быть в кнопках."""
    dates = []
    # Начинаем проверку со следующего дня (22 мая 2026) по 31 мая 2026
    start_date = datetime(2026, 5, 22)
    end_date = datetime(2026, 5, 31)
    
    current = start_date
    while current <= end_date:
        dates.append(current.strftime("%d.%m.%Y"))  # 22.05.2026
        dates.append(current.strftime("%Y-%m-%d"))  # 2026-05-22
        dates.append(f"data-date=\"{current.strftime('%Y-%m-%d')}\"") # внутри тега кнопки
        current += timedelta(days=1)
    return dates


def check_slots() -> str:
    """
    Возвращает:
    - "no_slots" если мест нет
    - "may_slots" если найден РЕАЛЬНЫЙ майский слот в коде кнопок
    - "other_slots" если открыты слоты на июнь/июль, но мая среди них нет
    """
    try:
        r = requests.get(TLS_URL, headers=HEADERS, timeout=20)
        html = r.text
        
        # 1. Проверяем базовые заглушки отсутствия мест
        for phrase in NO_SLOT_PHRASES:
            if phrase.lower() in html.lower():
                return "no_slots"
        
        if len(html) < 2000: # Увеличили порог длины страницы для защиты от пустых сбоев
            log.warning("Страница слишком короткая — возможно баг или блокировка")
            return "no_slots"
            
        # 2. Ищем ТОЧНЫЕ цифровые комбинации оставшихся дней мая
        may_dates = get_remaining_may_dates()
        for date_str in may_dates:
            if date_str in html:
                log.info(f"🎯 Найдена точная майская дата в коде кнопки: {date_str}")
                return "may_slots"
        
        # 3. Если заглушек нет, страница полноценная, но майских чисел в коде не найдено (значит там июнь)
        return "other_slots"
            
    except Exception as e:
        log.error(f"Ошибка запроса: {e}")
        return "no_slots"


def main():
    log.info("=" * 50)
    log.info("🚀 Монитор переведен на жесткий фильтр дат МАЯ")
    log.info(f"URL: {TLS_URL}")
    log.info("=" * 50)

    send_telegram(
        "🤖 <b>Монитор переведен на ультра-жесткий фильтр!</b>\n\n"
        "Теперь бот полностью игнорирует исчезновение или появление июня. "
        "Вспышка сработает <b>ТОЛЬКО</b> если в коде страницы физически появится цифровой маркер даты от <b>22.05.2026 до 31.05.2026</b>!"
    )

    check_num = 0
    alerted = False

    while True:
        check_num += 1
        now = datetime.now().strftime("%H:%M:%S")
        log.info(f"Проверка #{check_num} [{now}]...")

        status = check_slots()

        if status == "may_slots":
            if not alerted:
                log.info("🎉 РЕАЛЬНЫЙ МАЙСКИЙ СЛОТ НАЙДЕН!")
                send_telegram(
                    "🔥 <b>НАЙДЕН РЕАЛЬНЫЙ СЛОТ НА МАЙ!</b>\n\n"
                    "Бот засёк точную майскую дату в расписании кнопок!\n\n"
                    f"👉 <a href='{TLS_URL}'>ЗАПИСАТЬСЯ СЕЙЧАС</a>\n\n"
                    "Срочно беги на сайт, это не ложная тревога!"
                )
                alerted = True
        elif status == "other_slots":
            log.info("На сайте открыто лето. Майских дат в коде кнопок нет. Пропускаю.")
            if alerted:
                alerted = False
        else:
            log.info("Слотов нет вообще.")
            if alerted:
                alerted = False

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
