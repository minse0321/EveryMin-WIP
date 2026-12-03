#!/bin/sh
# Claude Code 상태줄: 받은 정보를 저장해 두고(사용량 최신화) 짧은 상태줄을 출력한다
in=$(cat)
printf '%s' "$in" > "$HOME/.claude/usage-alert/statusline-last.json"
printf '%s' "$in" | /usr/bin/python3 -c '
import json,sys,os,datetime
try:
    d=json.load(sys.stdin); r=d.get("rate_limits") or {}
    f=(r.get("five_hour") or {}).get("used_percentage"); w=(r.get("seven_day") or {}).get("used_percentage")
    if f is not None and w is not None:
        now=datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        open(os.path.expanduser("~/.claude/usage-alert/live.json"),"w").write(json.dumps({"t":now,"weekly":round(w),"five_hour":round(f)}))
        print(f"5시간 {round(f)}% · 주간 {round(w)}%")
    else:
        print((d.get("model") or {}).get("display_name",""))
except Exception:
    print("")'
