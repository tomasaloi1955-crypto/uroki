# -*- coding: utf-8 -*-
"""
Ежедневный автопостинг шортсов v2: один запуск = один ролик на YouTube.

  python autopost_shorts2.py        # следующий урок из очереди (11, 12, ...)
  python autopost_shorts2.py 10     # конкретный урок

Ролик собирается конвейером shorts_v2.py (фото-фоны + текст + ElevenLabs),
если ещё не собран. Что уже опубликовано — помнит shorts2_state.json.

Расписание (один раз):
  schtasks /Create /SC DAILY /ST 11:00 /TN "ArabicShorts2Daily" ^
           /TR "<путь>\autopost_shorts2.bat"
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).parent
STATE = HERE / "shorts2_state.json"

from promo import social_line, with_ad
from shorts_v2 import LESSONS, OUT_DIR, build_short, strip_accents


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"posted": []}


def save_state(st):
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2),
                     encoding="utf-8")


def meta(n):
    l = LESSONS[n]
    word = strip_accents(l["translit"]).split("—")[0].strip().rstrip("!?.")
    title = f'{l["hook"]} по-арабски: {l["ar"]} ({word}) #shorts'
    desc = with_ad(f'{l["teach"]}\n{l["cta"]}\n\n'
                   "#арабский #арабскийязык #арабскийснуля #учимарабский #shorts")
    return title[:100], desc


def social_caption(n):
    """Подпись для Instagram и TikTok (без ссылок — там они не кликаются)."""
    l = LESSONS[n]
    return "\n".join(s for s in (
        f'{l["hook"]} · {l["ar"]} · {l["translit"]}',
        l["teach"], l["cta"], social_line(),
        "#арабский #арабскийязык #арабскийснуля #учимарабский #reels #арабский_язык",
    ) if s)


def build_with_skip(st, queue):
    """Собирает первый урок из очереди, который получается собрать.
    Если урок не собрался (сбой фона, голоса, ffmpeg) — он уходит в
    st["failed"], и берётся следующий: одна плохая карточка больше не
    останавливает канал. Не больше 3 попыток за запуск."""
    import traceback
    for n in queue[:3]:
        video = OUT_DIR / f"short_{n:02d}.mp4"
        if video.exists():
            return n, video
        try:
            build_short(n)
            if video.exists():
                return n, video
            raise RuntimeError("видео не появилось")
        except Exception as e:
            traceback.print_exc()
            print(f"Урок {n} не собрался ({e}) — пропускаю, беру следующий",
                  flush=True)
            st.setdefault("failed", [])
            if n not in st["failed"]:
                st["failed"].append(n)
            save_state(st)
    raise SystemExit("Не удалось собрать ни один ролик из очереди")


def main():
    st = load_state()
    today = date.today().isoformat()
    if len(sys.argv) > 1:
        n = int(sys.argv[1])
        video = OUT_DIR / f"short_{n:02d}.mp4"
        if not video.exists():
            build_short(n)
    else:
        # Не больше одного ролика в день (на случай ручного перезапуска)
        if st.get("last_date") == today and os.environ.get("SHORTS_DRY") != "1":
            print("Сегодня «Слово дня» уже опубликовано — пропуск.")
            return
        skip = set(st["posted"]) | set(st.get("failed", []))
        queue = [k for k in sorted(LESSONS) if k not in skip]
        if not queue:
            print("Очередь пуста: все уроки опубликованы.")
            return
        n, video = build_with_skip(st, queue)

    title, desc = meta(n)
    if os.environ.get("SHORTS_DRY") == "1":
        # Проверка без публикации: ролик собран, в YouTube не уходит,
        # журнал не меняется (кроме списка несобравшихся уроков)
        print(f"ПРОВЕРКА: урок {n} собран — «{title}», не публикую.")
        return
    print(f"YouTube: урок {n} — «{title}»", flush=True)
    tags = ["арабский", "арабский язык", "с нуля", "shorts"]
    if all(os.environ.get(k) for k in
           ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        # Облако (GitHub Actions): доступ по секретам, без файлов токенов
        from social_post import yt_upload
        yt_upload(video, title, desc, tags)
    else:
        from upload_youtube import upload_video
        upload_video(video, title, desc, tags)
    if n not in st["posted"]:
        st["posted"].append(n)
    st["last_date"] = today
    save_state(st)

    # Тот же ролик — в Instagram Reels и TikTok (кто не настроен — пропуск)
    from cross_post import post_everywhere
    post_everywhere(video, social_caption(n))
    print("Готово на сегодня.")


if __name__ == "__main__":
    main()
