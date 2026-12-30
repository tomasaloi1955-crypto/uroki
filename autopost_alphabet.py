# -*- coding: utf-8 -*-
"""
Серия «Арабский алфавит» от онлайн-школы Tamra на YouTube «Arabic for Everyone».

28 роликов (по одному на букву) собирает репо halal-intel-youtube-agent (tamra/alphabet.py)
и кладёт в свой публичный релиз tamra-alphabet. Здесь их только выкладываем: на канале Tamra
буква выходит в пн/ср/сб, а здесь та же буква — на следующий день (вт/чт/вс) в 17:00 по Москве,
с описанием и ссылкой на бота Tamra. Один запуск = не больше одного ролика.

  python autopost_alphabet.py          # следующая буква, если сегодня её день
  python autopost_alphabet.py 5        # конкретная буква (ручной запуск)

Что уже вышло — помнит alphabet_afe_state.json.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).parent
STATE = HERE / "alphabet_afe_state.json"
RELEASE = os.getenv("ALPHABET_RELEASE_URL",
                    "https://github.com/tomasaloi1955-crypto/halal-intel-youtube-agent/releases/download/tamra-alphabet")
START = os.getenv("ALPHABET_START", "2027-01-05")
DAYS = {int(x) for x in os.getenv("ALPHABET_DAYS", "1,3,6").split(",") if x.strip()}  # вт, чт, вс
MSK = timezone(timedelta(hours=3))


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"next": 1, "posted": [], "last_date": None}


def save_state(st):
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch(n, dest: Path):
    r = requests.get(f"{RELEASE}/alphabet_{n:02d}.mp4.texts.json", timeout=60)
    r.raise_for_status()
    texts = r.json()["afe"]
    r = requests.get(f"{RELEASE}/alphabet_{n:02d}.mp4", timeout=300)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return texts


def main():
    st = load_state()
    now = datetime.now(MSK)
    today = now.date().isoformat()
    if len(sys.argv) > 1:
        n = int(sys.argv[1])
    else:
        if today < START or now.weekday() not in DAYS:
            print(f"Сегодня ({today}) буквы на Arabic for Everyone нет.")
            return
        if st.get("last_date") == today:
            print("Сегодня буква уже вышла — пропуск.")
            return
        n = st["next"]
        if n > 28:
            print("Все 28 букв уже вышли.")
            return
    video = HERE / "build" / f"alphabet_{n:02d}.mp4"
    video.parent.mkdir(parents=True, exist_ok=True)
    try:
        texts = fetch(n, video)
    except Exception as e:
        raise SystemExit(f"Ролика буквы {n} ещё нет в релизе Tamra ({e}) — попробуйте позже")
    title = texts["title"]
    desc = texts["caption"] + "\n\n" + " ".join(texts.get("hashtags") or [])
    tags = ["арабский алфавит", "арабский для детей", "арабский язык", "Tamra School", "shorts"]
    print(f"YouTube: буква {n} — «{title}»", flush=True)
    from social_post import yt_upload
    vid = yt_upload(video, title, desc, tags)
    st.setdefault("posted", []).append({"n": n, "date": today, "id": vid})
    if len(sys.argv) == 1:
        st["last_date"] = today
        st["next"] = n + 1
    save_state(st)
    print("Готово.")


if __name__ == "__main__":
    main()
