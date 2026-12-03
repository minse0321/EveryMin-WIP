# Claude usage alerts, even when the laptop is off

> A project in [EveryMin-WIP](../README.en.md).

[한국어](README.md) | **English**

A personal automation that sends my Claude Pro usage (5-hour limit and weekly limit) to my phone at fixed times every day, and nudges me to start working. I built it together with Claude Code. This README also covers what I tried, where I got stuck, and how I worked around it.

```text
맘디(🐙)가 빨리 일하래요!! 돈 아까워요 💸      ← "Momd says get to work!! Don't waste it"
🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩 5시간 100% 남음          ← 5-hour: 100% left
🟩🟩🟩🟩🟩🟩⬜⬜⬜⬜ 주간 62% 남음            ← weekly: 62% left
(주의 77% 지남, 일 00:00 리셋)               ← 77% of the week gone, resets Sun 00:00
(12/3(목) 9시 기준)                          ← as of Thu 12/3, 9am
```

> "Momd" (맘디) is my nickname for my Claude assistant (Claude Mom → Momd). The messages are in Korean.

## Why

On the Pro plan, weekly usage you don't use is simply gone at reset. So I used a **scheduled task** in the Claude Code desktop app to push "you've only used N% this week, get to work" to my phone at 9:00 and 17:00.

Then I noticed that **no alert arrived when my laptop was off.** Local scheduled tasks run inside the desktop app, and the push goes through that app too. With the laptop off, both stop.

## What I tried, and where it failed

| Attempt | Result | Why |
|---|---|---|
| Local scheduled task (original) | ❌ Nothing when the laptop is off | Runs inside the app; the push goes through the app |
| Cloud scheduled task (runs on Anthropic's servers) | ⚠️ Can push, can't read usage | Tested for real: a cloud session has no tool that reads plan usage |
| Scraping usage from claude.ai | ❌ Decided against it | Needs my login cookie on a server or in a script, which hands over the whole account |
| Building a separate app | ❌ No gain | The only place that can read usage is still the laptop |
| Background script overwriting an iCloud file | ⚠️ Blocked by macOS | It can't overwrite iCloud files another process created. Fixed by writing only to a folder the script creates itself |
| The app's own usage history file | ⚠️ Only 1–2 entries a day | Not fresh enough on its own, so I added more sources |

The core constraint: **usage can only be read on the laptop, but the alert has to arrive without the laptop.**

## How I solved it

I split the roles. **The laptop only writes the numbers down; the iPhone fires the alert itself.**

```text
[while the laptop is on]                         [always]
 status line ─┐ (every time I use Claude Code)
 app history ─┼─▶ usage_alert.py (every 5 min) ─▶ iCloud Drive/맘디알림/09시.txt, 17시.txt
 sched. task ─┘ (9/14/23h, Haiku)                       │
                                                       ▼
                               iPhone Shortcuts automation (9:00, 17:00) ─▶ notification

 Cloud scheduled task (8:59, 16:59, Haiku) ──────────────────────────────▶ Claude app push
```

1. **Collect usage (laptop, only while on)**
   - Status line script (`mac/statusline.sh`): saves the usage Claude Code reports every time I use it. Uses no tokens.
   - The app's usage history file (`plan-usage-history.json`).
   - Local scheduled task (`prompts/local-usage-reader.md`): reads usage at 9:00, 14:00 and 23:00 with the smallest model (Haiku).
   - The script uses **whichever is newest**.
2. **Pre-build the message** (`mac/usage_alert.py`, run by launchd every 5 minutes)
   - Computes the messages for the next 9:00 and 17:00 ahead of time and saves them to iCloud Drive.
   - If the laptop shuts down at 16:00, the 17:00 message already exists with the 16:00 numbers.
   - "% of the week elapsed" and the 5-hour reset are computed **for the alert time**. Stale numbers get an "(as of …)" line.
3. **Send the alert (iPhone, independent of the laptop)**
   - A Shortcuts automation reads that file at 9:00 and 17:00 and shows it as a notification.
4. **Bonus: cloud nudge**
   - The test showed the cloud can't read usage but *can* push. So one minute earlier (8:59, 16:59) a cloud task sends a nudge plus a one-line English motivational quote as a Claude app notification (`prompts/cloud-nudge.md`).

**Usage cost:** the Shortcuts alert, the message builder and the status line cost nothing. The cloud nudge runs on Haiku for about 7 seconds, and the local reader also uses Haiku, so both are tiny.

## Build your own

Assumes macOS, an iPhone, Claude Pro/Max and the Claude Code desktop app.

1. **Install the scripts**
   ```bash
   mkdir -p ~/.claude/usage-alert && cp mac/usage_alert.py mac/statusline.sh ~/.claude/usage-alert/ && chmod +x ~/.claude/usage-alert/statusline.sh
   ```
2. **Set the weekly reset:** check the weekly reset time on the app's usage card and put it in `WEEKLY_RESET` (KST; edit the `KST` constant for other time zones).
3. **Run every 5 minutes**
   - Replace `__HOME__` in `mac/com.example.usage-alert.plist` with your home folder.
   - Put it in `~/Library/LaunchAgents/` and run:
   ```bash
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.usage-alert.plist
   ```
4. **(Optional) Status line:** add `"statusLine": {"type": "command", "command": "<home>/.claude/usage-alert/statusline.sh"}` to `~/.claude/settings.json`.
5. **(Optional) Local scheduled task:** create one in the app from `prompts/local-usage-reader.md`.
6. **iPhone Shortcuts:** Automation → Time of Day (9:00, 17:00) → Run Immediately, with three actions:
   1. **Format Date:** Current Date, custom format `HH`
   2. **Get File:** iCloud Drive folder `맘디알림`, path `[Formatted Date]시.txt`
   3. **Show Notification:** body = the file, title as you like
7. **(Optional) Cloud nudge:** create a scheduled task on claude.ai following `prompts/cloud-nudge.md`.

## Caveats

- `plan-usage-history.json` and the status line's `rate_limits` field are undocumented internals. An app update may change them.
- I haven't confirmed the status line source in a real session yet. The other two sources work on their own.
- Usage spent on the phone or web while the laptop is fully off isn't reflected.
- The notification icon is always the Shortcuts icon (an iOS limitation).
- The background script can only write to an iCloud folder it created itself. Don't create the folder by hand; let the script do it.

## Feedback welcome

If you know a better way, especially an **official, safe way to read plan usage without the laptop**, please open an Issue or a PR. This is my first automation of this kind, so any feedback is appreciated.

## License

MIT
