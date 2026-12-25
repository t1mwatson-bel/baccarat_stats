import os
import sys
import requests
import json
import time
from datetime import datetime
import pytz

# =====================================================================
# НАСТРОЙКИ
# =====================================================================

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("BOT_TOKEN_PROGNOZ")
CHAT_ID = os.getenv("CHAT_ID_21") or os.getenv("CHAT_ID")

# 👇 ID ДЛЯ УВЕДОМЛЕНИЙ БЕРЕТСЯ ИЗ ПЕРЕМЕННОЙ ОКРУЖЕНИЯ
MY_ID = os.getenv("MY_ID")

if not BOT_TOKEN or not CHAT_ID:
    print("❌ Ошибка: BOT_TOKEN или CHAT_ID не заданы!", flush=True)
    sys.exit(1)

if not MY_ID:
    print("⚠️ Внимание: переменная MY_ID не задана. Уведомления об ошибках отправляться не будут.", flush=True)

MOSCOW_TZ = pytz.timezone("Europe/Moscow")

BASE_URL = "https://rb0q652qykep.top"
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# Файл закрепления номеров за играми
GAME_NUMBERS_FILE = "game_numbers.json"

processed_games = set()


# Номер каждой игры закрепляется за ее ID
game_numbers = {}

SUITS_NAMES = {
    0: "♠️",
    1: "♣️",
    2: "♦️",
    3: "♥️"
}

RANKS = {
    1: "A", 2: "2", 3: "3", 4: "4",
    5: "5", 6: "6", 7: "7", 8: "8",
    9: "9", 10: "10", 11: "J",
    12: "Q", 13: "K", 14: "A"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": f"{BASE_URL}/ru/live/2050671-baccara",
    "Cookie": "platform_type=desktop; auid=ua+l6mqq/My6Dm18AzGiAg==; lng=ru; cookies_agree_type=3; tzo=5; is12h=0; fatman_uuid=6130f537-4410-1609-a97d-d8e42c9bd207; che_g=256be28c-6643-4128-98f0-0b48cd8335d1; referral_values=%7B%22type%22%3A%22reflinkid%22%2C%22val%22%3A%22s_50970m_355c_%22%2C%22additional%22%3A%7B%22name_tag%22%3A%22tag%22%7D%7D; reflinkid=s_50970m_355c_; sh.session.id=8fd49537-b74b-421a-937d-c6cd70d37f4f; SESSION=5b56b60163a07a81e5a746330aceeb18; _ga=GA1.1.331026452.1789590750; _ga_7JGWL9SV66=GS2.1.s1789590750$o1$g1$t1789590772$j38$l0$h724394072; window_width=1056"
}

# Переменные для защиты от спама уведомлений
last_error_time = 0
ERROR_COOLDOWN = 60  # секунд между уведомлениями об ошибке

# =====================================================================
# ЗАГРУЗКА И СОХРАНЕНИЕ НОМЕРОВ
# =====================================================================

def load_game_numbers():
    global game_numbers

    try:
        if os.path.exists(GAME_NUMBERS_FILE):
            with open(GAME_NUMBERS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, dict):
                game_numbers = data

            print(
                f"💾 Загружено закрепленных номеров: {len(game_numbers)}",
                flush=True
            )

    except Exception as e:
        print(f"⚠️ Ошибка загрузки номеров: {e}", flush=True)
        game_numbers = {}


def save_game_numbers():
    try:
        temp_file = GAME_NUMBERS_FILE + ".tmp"

        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(
                game_numbers,
                f,
                ensure_ascii=False,
                indent=2
            )

        os.replace(temp_file, GAME_NUMBERS_FILE)

    except Exception as e:
        print(f"❌ Ошибка сохранения номеров: {e}", flush=True)


# =====================================================================
# НУМЕРАЦИЯ ПО ВРЕМЕНИ ПЕРВОГО ПОЯВЛЕНИЯ КАРТ
# =====================================================================

def get_current_game_number():
    dt = datetime.now(MOSCOW_TZ)

    minutes = (dt.hour * 60 + dt.minute - 180) % 1440

    return minutes + 1


def get_game_number(game_id):
    game_id = str(game_id)

    if game_id in game_numbers:
        return int(game_numbers[game_id])

    number = get_current_game_number()

    game_numbers[game_id] = number

    save_game_numbers()

    print(
        f"🕒 Первые карты игры ID {game_id}. "
        f"Присвоен номер #N{number}",
        flush=True
    )

    return number


# =====================================================================
# УВЕДОМЛЕНИЯ ОБ ОШИБКАХ
# =====================================================================

def send_error_notification(error_text):
    global last_error_time
    
    if not MY_ID:
        return
        
    current_time = time.time()
    
    # Защита от спама: шлем не чаще раза в минуту
    if current_time - last_error_time < ERROR_COOLDOWN:
        return
        
    last_error_time = current_time

    print(f"📤 Попытка отправить уведомление в Telegram (ID: {MY_ID})...", flush=True)

    try:
        payload = {
            "chat_id": MY_ID,
            "text": f"⚠️ ОШИБКА В РАБОТЕ БОТА\n\n{error_text}"
        }
        
        response = requests.post(
            API + "/sendMessage",
            json=payload,
            timeout=15
        )

        data = response.json()

        if response.status_code == 200 and data.get("ok"):
            print("✅ Уведомление об ошибке УСПЕШНО отправлено в Telegram", flush=True)
        else:
            print(f"❌ Telegram ОТКАЗАЛ в отправке: {data}", flush=True)

    except Exception as e:
        print(f"❌ КРИТИЧЕСКАЯ ОШИБКА ОТПРАВКИ В TELEGRAM: {e}", flush=True)


# =====================================================================
# ПОЛУЧЕНИЕ ИГР
# =====================================================================

def get_active_games():
    try:
        url = (
            f"{BASE_URL}/service-api/main-live-feed/v3/games1x2"
            "?cfView=3&count=40&fcountry=1&gr=2336&grMode=4"
            "&lng=ru&ref=1&selectedMs=1.236.2050671,10.236"
        )

        response = requests.get(
            url,
            headers=HEADERS,
            timeout=10
        )

        if response.status_code == 200:
            data = response.json()

            games = (
                data if isinstance(data, list)
                else data.get("Value", [])
            )

            return [
                g for g in games
                if g.get("liga", {}).get("id") == 2050671
            ]

    except Exception as e:
        print(f"❌ Ошибка API: {e}", flush=True)
        send_error_notification(str(e))

    return []


# =====================================================================
# ОБРАБОТКА КАРТ
# =====================================================================

def parse_cards(value_str):
    if not value_str or value_str == "[]":
        return []

    try:
        data = (
            json.loads(value_str)
            if isinstance(value_str, str)
            else value_str
        )

        return data if isinstance(data, list) else []

    except Exception:
        return []


def format_cards(cards):
    res = []

    for c in cards:
        if not isinstance(c, dict):
            continue

        suit = SUITS_NAMES.get(c.get("S", 0), "?")
        rank = RANKS.get(c.get("R", 0), str(c.get("R", 0)))

        res.append(f"{rank}{suit}")

    return "".join(res)


def calculate_score(cards):
    score = 0

    for c in cards:
        if not isinstance(c, dict):
            continue

        r = c.get("R", 0)

        if r in (1, 14):
            score += 1
        elif 2 <= r <= 9:
            score += r

    return score % 10


# =====================================================================
# СОСТОЯНИЕ ИГРЫ
# =====================================================================

def is_game_finished(state):
    return str(state).lower().strip() in (
        "win1",
        "win2",
        "draw",
        "finished",
        "gameover",
        "endgame",
        "result",
        "resultgame",
        "completed"
    )


def get_arrow(state):
    s = str(state).lower().strip()

    if s == "prematch":
        return "◀️"

    if is_game_finished(s):
        return ""

    return "▶️"


# =====================================================================
# ФОРМИРОВАНИЕ СООБЩЕНИЯ
# =====================================================================

def build_message(
    game_num,
    game_id,
    p_cards,
    d_cards,
    p_score,
    d_score,
    state
):
    p_hand = format_cards(p_cards)
    d_hand = format_cards(d_cards)

    total = p_score + d_score

    if is_game_finished(state):

        tags = (
            " #R"
            if len(p_cards) == 2 and len(d_cards) == 2
            else ""
        )

        if p_score == d_score:
            return (
                f"#N{game_num} {p_score} ({p_hand}) - "
                f"🔰{d_score} ({d_hand}) #X #T{total}"
                f"{tags} (ID: {game_id})"
            )

        if p_score > d_score:
            return (
                f"#N{game_num} ✅{p_score} ({p_hand}) - "
                f"{d_score} ({d_hand}) #П1 #T{total}"
                f"{tags} (ID: {game_id})"
            )

        return (
            f"#N{game_num} {p_score} ({p_hand}) - "
            f"✅{d_score} ({d_hand}) #П2 #T{total}"
            f"{tags} (ID: {game_id})"
        )

    return (
        f"#N{game_num}. {p_score}({p_hand}) "
        f"{get_arrow(state)} {d_score}({d_hand}) "
        f"#T{total} (ID: {game_id})"
    )


# =====================================================================
# TELEGRAM
# =====================================================================

def send_message(text):
    try:
        r = requests.post(
            API + "/sendMessage",
            json={
                "chat_id": CHAT_ID,
                "text": text
            },
            timeout=10
        )

        data = r.json()

        if r.status_code == 200 and data.get("ok"):
            return data["result"]["message_id"]

        print(f"❌ Telegram send error: {data}", flush=True)

    except Exception as e:
        print(f"❌ Ошибка отправки: {e}", flush=True)

    return None


def edit_message(message_id, text):
    try:
        r = requests.post(
            API + "/editMessageText",
            json={
                "chat_id": CHAT_ID,
                "message_id": message_id,
                "text": text
            },
            timeout=10
        )

        data = r.json()

        if data.get("ok"):
            return True

        if "message is not modified" in str(data).lower():
            return True

        print(f"❌ Telegram edit error: {data}", flush=True)

    except Exception as e:
        print(f"❌ Ошибка редактирования: {e}", flush=True)

    return False


# =====================================================================
# ОСНОВНОЙ ЦИКЛ
# =====================================================================

DELIVERY_FILE = "baccarat_delivery.json"
records = {}


def save_delivery():
    tmp = DELIVERY_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"chat": str(CHAT_ID), "games": records}, f, ensure_ascii=False)
    os.replace(tmp, DELIVERY_FILE)


def load_delivery():
    if not os.path.exists(DELIVERY_FILE):
        return
    with open(DELIVERY_FILE, encoding="utf-8") as f:
        data = json.load(f)
    if data["chat"] == str(CHAT_ID):
        records.update(data["games"])
        processed_games.update(k for k, v in records.items() if v.get("done"))


def hand(raw):
    cards = parse_cards(raw)
    if len(cards) > 3:
        raise ValueError("слишком много карт")
    result = []
    for c in cards:
        rank, suit = int(c["R"]), int(c["S"])
        if rank not in RANKS or suit not in SUITS_NAMES:
            raise ValueError("неизвестная карта")
        result.append({"R": rank, "S": suit})
    return result


def complete_layout(p, b):
    """Standard baccarat draw table. Require every expected card."""
    if min(len(p), len(b)) < 2:
        return False
    x, y = calculate_score(p[:2]), calculate_score(b[:2])
    if max(x, y) >= 8:
        return len(p) == len(b) == 2
    if len(p) != (3 if x <= 5 else 2):
        return False
    if len(p) == 2:
        draw = y <= 5
    else:
        z = calculate_score(p[2:])
        draw = (y <= 2 or (y == 3 and z != 8) or
                (y == 4 and 2 <= z <= 7) or (y == 5 and 4 <= z <= 7)
                or (y == 6 and z in (6, 7)))
    return len(b) == (3 if draw else 2)


def observe(game, now):
    gid = str(game["id"])
    if gid in processed_games or records.get(gid, {}).get("final"):
        return
    stat = game["scores"]["statistic"]["main"]
    p, b = hand(stat.get("P")), hand(stat.get("B"))
    if not p and not b:
        return
    number = get_game_number(gid)
    row = records.setdefault(gid, dict(number=number, created=now, retry=0))
    row["missing"] = 0
    state = str(stat.get("S", ""))
    final = is_game_finished(state)
    if len(p) < len(row.get("p", [])) or len(b) < len(row.get("b", [])):
        return
    if final and min(len(p),len(b)) < 2:
        return
    row.update(p=p, b=b, state=state, final=final)
    if final:
        row["retry"] = 0


def deliver(gid, row, now):
    p, b = row["p"], row["b"]
    text = build_message(row["number"], gid, p, b, calculate_score(p),
                         calculate_score(b), row["state"])
    if row.get("inferred"):
        text += " #поКартам"
    if text == row.get("sent") or now < row["retry"]:
        return
    if row.get("mid"):
        ok = edit_message(row["mid"], text)
    else:
        row["mid"] = send_message(text)
        ok = bool(row["mid"])
    if not ok:
        row["fails"] = row.get("fails", 0) + 1
        row["retry"] = now + min(90, 2 ** min(7, row["fails"]))
        print(f"Повтор Telegram #N{row['number']} ID {gid}, попытка {row['fails']}", flush=True)
    else:
        row.update(sent=text, fails=0, retry=0)
        if row["final"]:
            row["done"] = True
            processed_games.add(gid)
            print(f"Финал #N{row['number']} ID {gid} ({row['state']})", flush=True)
    save_delivery()


def tick(games, now):
    # Empty feed or transport errors never establish disappearance.
    visible = {str(g["id"]) for g in games if g.get("id")}
    for game in games:
        try:
            if game.get("id"):
                observe(game, now)
        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            print(f"Ошибка карт ID {game.get('id')}: {exc}", flush=True)
    latest = max((records[k]["created"] for k in visible if k in records), default=0)
    dirty = False
    queue = []
    for gid, row in list(records.items()):
        if row.get("done"):
            if now-row["created"] > 7200:
                del records[gid]
                processed_games.discard(gid)
                dirty = True
            continue
        if not row.get("final") and gid not in visible and latest > row["created"]:
            row["missing"] = row.get("missing", 0)+1
            if row["missing"] >= 2 and row.get("p") and complete_layout(row["p"],row["b"]):
                row.update(final=True, inferred=True, state="finished", retry=0)
                dirty = True
            elif row["missing"] == 2:
                print(f"Нет полного результата #N{row['number']} ID {gid}, жду API", flush=True)
        if not row.get("final") and now-row["created"] > 7200:
            print(f"Не подтверждена #N{row['number']} ID {gid}", flush=True)
            del records[gid]
            dirty = True
            continue
        if "p" in row:
            queue.append((gid,row))
            if row["final"] and not row.get("queued"):
                row["queued"] = True
                dirty = True
    if dirty:
        save_delivery()
    for gid, row in sorted(queue, key=lambda item: not item[1]["final"]):
        deliver(gid,row,now)


def main():
    load_game_numbers()
    load_delivery()
    print("Баккара 24/7 · контроль финалов · 03:00 МСК — #N1", flush=True)
    while True:
        try:
            tick(get_active_games(), time.time())
            time.sleep(2)
        except Exception as e:
            print(f"Ошибка основного цикла: {e}", flush=True)
            send_error_notification(f"Основной цикл: {e}")
            time.sleep(5)


if __name__ == "__main__":
    main()
