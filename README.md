# hackwatch

Polls Devfolio, Unstop and Devpost (MLH optional) every 30 min via GitHub Actions and pings you on Telegram.

**What you get**
- 🆕 a new hackathon appears · 🟢 registration just opened · ⏰ closes within 48h
- A daily 9am IST digest of everything whose registration is open right now (and what opens soon). It doubles as a heartbeat: no digest = check the Actions tab.
- ⚠️ an alert if a source fails 3 runs in a row (API change, or the site blocking GitHub's IPs).
- The first run sends only the digest, not one alert per existing hackathon.

**Rules** (`config.yaml`): online always passes (India + global). In-person/hybrid passes only in Bengaluru/Bangalore/Chennai, or if it looks major (platform-featured, keyword match like Smart India Hackathon/ETHGlobal/big-tech, or prize ≥ $10k).

## Setup
1. Telegram: message **@BotFather** → `/newbot` → copy the token. Send any message to your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `message.chat.id`.
2. Push this folder to a new GitHub repo (private is fine).
3. Repo → Settings → Secrets and variables → Actions → add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
4. Actions tab → enable workflows → run **hackwatch** manually once. You should get the digest.

## Local use
```
pip install -r requirements.txt
python -m hackwatch --dry-run        # print what would be sent
TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python -m hackwatch --test-telegram
python -m pytest
```

## Known limits
- Uses the sites' unofficial JSON endpoints (found via the browser network tab); they can change without notice.
- Not yet verified from GitHub's runners: some sites block datacenter IPs. If so you'll get the ⚠️ alert; the fix is to run it on a home machine/Pi with cron instead.
- Devpost has no separate registration deadline, so its "closes" date is the submission deadline.
- Unstop prize amounts and the MLH adapter are best-effort/untested.
- GitHub pauses scheduled workflows on repos with no activity for 60 days.
