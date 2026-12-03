#!/usr/bin/env python3
"""맘디 사용량 알림 문장 만들기 (토큰 사용 없음).

Claude 앱이 저장하는 plan-usage-history.json의 마지막 기록을 읽어,
다음 09시·17시에 아이폰 단축어가 띄울 알림 문장을 iCloud Drive에 써 둔다.
launchd가 10분마다 실행한다. 노트북이 꺼져 있으면 마지막으로 쓴 문장이 그대로 남는다.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HOME = os.path.expanduser("~")
HISTORY = os.path.join(HOME, "Library/Application Support/Claude/plan-usage-history.json")
OUT_DIR = os.environ.get("ALERT_OUT_DIR") or os.path.join(HOME, "Library/Mobile Documents/com~apple~CloudDocs/맘디알림")
# 여러 계정을 쓰면 해당 조직 ID만 고르도록 환경 변수로 지정할 수 있다(없으면 모든 기록 사용)
ORG = os.environ.get("CLAUDE_ORG_ID")
# 주간 한도 리셋 시각 하나(앱 사용량 카드에서 확인). 지난 시각이면 7일씩 넘겨 계산한다.
# 예: WEEKLY_RESET=2026-12-06T00:00 (한국시간)
RESET_ANCHOR = datetime.fromisoformat(os.environ.get("WEEKLY_RESET", "2026-12-06T00:00")).replace(tzinfo=KST)
WEEK = timedelta(days=7)
SLOTS = (9, 17)
DAYS = "월화수목금토일"


def next_reset_after(t):
    r = RESET_ANCHOR
    while r <= t:
        r += WEEK
    while r - WEEK > t:
        r -= WEEK
    return r


LIVE = os.path.join(HOME, ".claude/usage-alert/live.json")


def last_sample():
    """앱 기록(하루 1~2번)과 예약 작업이 적은 live.json(8:50·16:50) 중 더 최근 값을 쓴다."""
    cands = []
    try:
        with open(HISTORY, encoding="utf-8") as f:
            data = json.load(f)
        samples = [s for s in data.get("samples", []) if not ORG or s.get("org") == ORG] or data.get("samples", [])
        s = max(samples, key=lambda s: s["t"])
        cands.append((datetime.fromtimestamp(s["t"] / 1000, KST), s["u"].get("sd", 0), s["u"].get("fh", 0)))
    except Exception:
        pass
    try:
        with open(LIVE, encoding="utf-8") as f:
            d = json.load(f)
        cands.append((datetime.fromisoformat(d["t"]).astimezone(KST), int(d["weekly"]), int(d["five_hour"])))
    except Exception:
        pass
    if not cands:
        raise SystemExit("사용량 기록 없음")
    return max(cands, key=lambda c: c[0])


def fmt_when(t):
    return f"{t.month}/{t.day}({DAYS[t.weekday()]}) {t.hour}시"


EMOJIS = "🐣🐥🐰🐻🐼🦊🐯🐨🐸🐧🐹🐶🐱🦄🐙🦖🐳🦦🦔🐝🍀🌷🌻🍓🍑🍙🧁🍩🔥⭐️🌈🎈🎀🚀💪👀"


def emoji_for(slot_time):
    # 알림마다 바뀌지만, 같은 알림의 문장은 5분마다 다시 만들어도 그대로 유지된다
    import random
    pool = [e for e in EMOJIS.replace("️", "")]
    return random.Random(slot_time.strftime("%Y%m%d%H")).choice(pool)


def message(slot_time, sampled_at, sd, fh):
    reset = next_reset_after(slot_time)
    start = reset - WEEK
    fresh_week = sampled_at < start  # 기록 뒤에 주간 리셋이 지나갔으면 새 주
    if fresh_week:
        sd = 0
    # 5시간 한도는 마지막 기록에서 5시간이 지났으면 다 풀린 것
    if slot_time - sampled_at >= timedelta(hours=5):
        fh = 0
    passed = round((slot_time - start) / WEEK * 100)
    reset_txt = f"{DAYS[reset.weekday()]} {reset.strftime('%H:%M')}"
    stale = slot_time - sampled_at > timedelta(minutes=40) and not fresh_week
    basis = f"\n({fmt_when(sampled_at)} 기준)" if stale else ""
    me = f"맘디({emoji_for(slot_time)})"

    if fresh_week:
        head = f"{me}가 새 주 시작이래요!! 🚀"
    elif sd < passed - 10:
        head = f"{me}가 빨리 일하래요!! 돈 아까워요 💸"
    elif sd > passed + 10:
        head = f"{me}가 천천히 하래요~ 큰 작업은 나눠서"
    else:
        head = f"{me}가 딱 좋대요! 오늘도 하나 끝내요"

    # 막대를 줄 맨 앞에 둬야 폰(비례 글꼴)에서도 막대와 글자가 세로로 맞는다
    five = f"{bar(100 - fh)} 5시간 {100 - fh}% 남음" + (" · 잠깐 쉬어요" if fh >= 80 else "")
    week = f"{bar(100 - sd)} 주간 {100 - sd}% 남음\n(주의 {passed}% 지남, {reset_txt} 리셋)"
    return f"{head}\n{five}\n{week}{basis}"


def bar(left, cells=10):
    """남은 양을 칸 10개로: 🟩 남음, ⬜ 씀. 20% 이하면 🟥로 경고"""
    n = max(0, min(cells, round(left / 100 * cells)))
    full = "🟥" if left <= 20 else "🟩"
    return full * n + "⬜" * (cells - n)


def upcoming(now, hour):
    t = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    return t if t > now else t + timedelta(days=1)


def write(path, text):
    # iCloud Drive는 백그라운드 작업의 이름 바꾸기(os.replace)를 막아서 바로 덮어쓴다
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return
    except OSError:
        pass
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    now = datetime.now(KST)
    if len(sys.argv) > 1:  # 시험용: usage_alert.py 2026-12-04T17:00
        now = datetime.fromisoformat(sys.argv[1]).replace(tzinfo=KST) - timedelta(minutes=1)
    sampled_at, sd, fh = last_sample()
    os.makedirs(OUT_DIR, exist_ok=True)
    for h in SLOTS:
        write(os.path.join(OUT_DIR, f"{h:02d}시.txt"), message(upcoming(now, h), sampled_at, sd, fh))
    write(os.path.join(OUT_DIR, "상태.json"), json.dumps({
        "마지막 기록": sampled_at.isoformat(), "주간 사용%": sd, "5시간 사용%": fh,
        "문장 만든 시각": datetime.now(KST).isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
