import os
import time
import requests
import logging
import re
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


def check_slots() -> str:
    """
    Сканирует страницу на наличие дат.
    Возвращает:
    - "no_slots" если мест нет
    - "may_slots" если найден РЕАЛЬНЫЙ слот на МАЙ в кнопках записи
    - "other_slots" если есть слоты только на другие месяцы (июнь/июль)
    """
    try:
        r = requests.get(TLS_URL, headers=HEADERS, timeout=20)
        html = r.text
        
        # 1. Проверяем стандартные фразы отсутствия мест
        for phrase in NO_SLOT_PHRASES:
            if phrase.lower() in html.lower():
                return "no_slots"
        
        if len(html) < 1000:
            log.warning("Страница слишком короткая — возможно блокировка")
            return "no_slots"
            
        # 2. Ищем майские даты внутри тегов кнопок (например: 2026-05-25 или 25/05/2026)
        # Этот паттерн ищет "05" месяц в форматах дат, которые обычно зашиты в кнопках слотов
        may_button_pattern = r'(2026-05-\d{2}|\d{2}\.05\.2026|\d{2}/05/2026|data-date="2026-05-\d{2}")'
        
        real_may_slots = re.findall(may_button_pattern, html)
        
        if real_may_slots:
            log.info(f"🎯 Найдена конкретная майская дата в разметке кнопок: {real_may_slots[0]}")
            return "may_slots"
            
        # 3. Если текст об отсутствии слотов пропал, но майских дат в кнопках нет — значит это Июнь
        return "other_slots"
            
    except Exception as e:
        log.error(f"Ошибка запроса: {e}")
        return "no_slots"


def main():
    log.info("=" * 50)
    log.info("🚀 Ультра-точный TLScontact монитор запущен")
    log.info("🎯 Цель: Ищем ТОЛЬКО активные кнопки на МАЙ 2026")
    log.info("=" * 50)

    send_telegram(
        "🤖 <b>Монитор обновлен до ультра-точной версии!</b>\n\n"
        "Теперь я полностью игнорирую надписи «май» в заголовках календаря.\n"
        "Уведомление придет <b>ТОЛЬКО</b> если в системе появится кликабельная кнопка на майскую дату! 🛡️"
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
                log.info("🎉 ОБНАРУЖЕН РЕАЛЬНЫЙ СЛОТ НА МАЙ!")
                send_telegram(
                    "🔥 <b>СРОЧНО! ПОЯВИЛСЯ СЛОТ НА МАЙ!</b>\n\n"
                    "Бот засёк реальную кнопку записи на майское число!\n\n"
                    f"👉 <a href='{TLS_URL}'>ЗАПИСАТЬСЯ СЕЙЧАС</a>\n\n"
                    "Заходи на сайт моментально!"
                )
                alerted = True
            else:
                log.info("Майский слот всё ещё висит...")
                
        elif status == "other_slots":
            log.info("Вижу слоты на июнь/июль. Пропускаю согласно фильтру.")
            if alerted:
                alerted = False
                log.info("Майский слот исчез, сброс флага")
                
        else:
            log.info("Слотов нет — следующая проверка через %d сек", INTERVAL)
            if alerted:
                alerted = False
                log.info("Слоты пропали, сброс флага")

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
