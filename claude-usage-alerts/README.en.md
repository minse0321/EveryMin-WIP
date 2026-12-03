# Claude usage alerts, even when the laptop is off

> A project in [EveryMin-WIP](../README.en.md).

[한국어](README.md) | **English**

Every day at 9am and 5pm my phone tells me how much of my Claude Pro usage is left. It works whether or not my laptop is on. It looks like this:

```text
맘디(🐙)가 빨리 일하래요!! 돈 아까워요 💸      ← "Momd says get to work!! Don't waste it"
🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩 5시간 100% 남음          ← 5-hour: 100% left
🟩🟩🟩🟩🟩🟩⬜⬜⬜⬜ 주간 62% 남음            ← weekly: 62% left
(주의 77% 지남, 일 00:00 리셋)               ← 77% of the week gone, resets Sun 00:00
(12/3(목) 9시 기준)                          ← as of Thu 12/3, 9am
```

Momd (맘디) is the Claude agent that looks after all my other agents, like a mom keeping the house running (Claude Mom → Momd). The messages are in Korean. I built this with Claude Code.

## It started with one missing alert

On the Pro plan, weekly usage you don't spend is just gone at reset. I hated wasting it, so I had a scheduled task in the Claude Code desktop app ping my phone twice a day: "you've only used N% this week, get to work."

Then I noticed the ping never came on days my laptop was off. Local scheduled tasks run inside the desktop app, and the push goes out through that app too. Laptop off, nothing runs.

## What I tried, and where it broke

My first idea was to move it to a cloud scheduled task. Those run on Anthropic's servers, so the laptop doesn't matter. I tested it, and the push reached my phone fine. But there was no way to read my usage. A cloud session simply has no tool for it.

I also thought about scraping usage from claude.ai. That would mean putting my login cookie into a script, which is basically handing over the keys to my account, so I dropped it. Building a separate app wouldn't help either, since the laptop is still the only place that can read usage.

So the problem came down to this: the number can only be read on the laptop, but the alert has to arrive without it.

I hit two more walls while building. First, macOS refused to let my background script overwrite a file in iCloud Drive, because another process had created it. Having the script write only to a folder it creates itself fixed that. Second, the app's own usage history file only gets one or two entries a day, which is too stale on its own, so I added two more places to get the number from.

## How I got around it

I split the job in two. The laptop just writes the numbers down, and the iPhone fires the alert on its own.

```text
[while the laptop is on]                         [always]
 status line ─┐ (every time I use Claude Code)
 app history ─┼─▶ usage_alert.py (every 5 min) ─▶ iCloud Drive/맘디알림/09시.txt, 17시.txt
 sched. task ─┘ (9/14/23h, Haiku)                       │
                                                       ▼
                               iPhone Shortcuts automation (9:00, 17:00) ─▶ notification

 Cloud scheduled task (8:59, 16:59, Haiku) ──────────────────────────────▶ Claude app push
```

While the laptop is on, usage comes from three places: the value the status line catches every time I use Claude Code (`mac/statusline.sh`), the app's history file (`plan-usage-history.json`), and a scheduled task that reads it straight from the app at 9am, 2pm and 11pm using Haiku (`prompts/local-usage-reader.md`). Whichever is newest wins.

`mac/usage_alert.py` runs every five minutes through launchd and writes the next 9am and 5pm messages to iCloud Drive ahead of time. If the laptop shuts down at 4pm, the 5pm message is already sitting there with the 4pm numbers. How much of the week has passed, and whether the 5-hour limit has reset, are worked out for the moment the alert goes off. If the number is old, the message says when it's from.

The iPhone side is a Shortcuts automation that reads that file at 9am and 5pm and shows it. The laptop isn't involved.

Testing gave me one more idea. The cloud can't read usage, but it can send a push, so one minute earlier, at 8:59 and 4:59, a cloud task sends a quick nudge plus a one-line English pep talk as a Claude app notification (`prompts/cloud-nudge.md`).

It barely touches my usage. The Shortcuts alert, the message builder and the status line use no tokens at all. The cloud nudge is about seven seconds of Haiku, and the local task runs on Haiku too.

## Build your own

You need macOS, an iPhone, Claude Pro or Max, and the Claude Code desktop app.

1. Copy the scripts in.
   ```bash
   mkdir -p ~/.claude/usage-alert && cp mac/usage_alert.py mac/statusline.sh ~/.claude/usage-alert/ && chmod +x ~/.claude/usage-alert/statusline.sh
   ```
2. Look up your weekly reset time on the app's usage card and put it in `WEEKLY_RESET` (KST; change the `KST` constant for other time zones).
3. Make it run every five minutes. Replace `__HOME__` in `mac/com.example.usage-alert.plist` with your home folder, drop it into `~/Library/LaunchAgents/`, and run:
   ```bash
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.usage-alert.plist
   ```
4. (Optional) Status line: add `"statusLine": {"type": "command", "command": "<home>/.claude/usage-alert/statusline.sh"}` to `~/.claude/settings.json`.
5. (Optional) Local scheduled task: create one in the app from `prompts/local-usage-reader.md`.
6. In iPhone Shortcuts, make an automation: Time of Day (9:00 and 17:00), Run Immediately, with three actions.
   1. Format Date: Current Date, custom format `HH`
   2. Get File: iCloud Drive folder `맘디알림`, path `[Formatted Date]시.txt`
   3. Show Notification: body is the file, title is up to you
7. (Optional) Cloud nudge: set up a scheduled task on claude.ai following `prompts/cloud-nudge.md`.

## Things to know

`plan-usage-history.json` and the status line's `rate_limits` field aren't documented anywhere, so an app update could change them. I also haven't confirmed the status line source in a real session yet, though the other two sources work fine without it.

Usage spent on your phone or the web while the laptop is fully off won't show up. The notification icon is stuck as the Shortcuts icon, which is an iOS limitation. And the background script can only write to an iCloud folder it made itself, so don't create the folder by hand. Let the script do it.

## Feedback

If you know a better way, I'd love to hear it, especially an official, safe way to read plan usage without the laptop. Issues and PRs are both welcome. This is my first automation like this, so any feedback helps.

## License

MIT
