# Hosting Genius Bot 24/7 (free)

Passive replies and the security monitor only work while the bot is connected to Discord, so it
has to run nonstop. GitHub Actions can't do that (jobs stop after 6 hours). The free option that
fits is an **Oracle Cloud "Always Free" ARM server**: it runs 24/7, and the free allowance
(2 CPUs / 12 GB RAM total as of 2026) is far more than Genius Bot needs.

Total time: about 30–45 minutes the first time. After that, updates are one command.

> **Run only one copy of the bot.** Two copies using the same token both answer every question.
> Stop the bot on your PC (Ctrl+C in its cmd window) before you start it on the server.

---

## 1. Create the Oracle Cloud account

1. Go to **cloud.oracle.com/free** → **Start for free**.
2. Pick your **Home Region** carefully: it can't be changed later, and free ARM servers can only
   be created there. Pick one near you (for Florida: US East (Ashburn) or US South (Phoenix)).
   Some regions are often "out of capacity" for free ARM servers; if that happens, step 2 just
   needs a few retries.
3. Oracle asks for a card to verify your identity. Always Free resources are not charged.

## 2. Create the server

In the Oracle console: **☰ → Compute → Instances → Create instance**.

| Setting | Choose |
|---|---|
| Name | `genius-bot` |
| Image | **Canonical Ubuntu 24.04** (click *Change image*) |
| Shape | *Change shape* → **Ampere** → **VM.Standard.A1.Flex**, **1 OCPU, 3 GB memory** |
| Networking | Create new virtual cloud network + **public subnet**, **Assign a public IPv4 address** |
| SSH keys | **Generate a key pair for me** → **Save private key** (keep this file safe) |
| Boot volume | leave the default |

Click **Create**. If you get **"Out of capacity for shape VM.Standard.A1.Flex"**, try a different
*Availability domain* on the same page, or try again later.

**Why 1 OCPU / 3 GB and not the full 2 / 12?** Oracle reclaims "idle" Always Free servers. On ARM
servers that means CPU, network **and memory** all under 20% for 7 days. A Discord bot barely uses
CPU or network, but the bot plus its search model use about 0.8–1 GB of RAM. On a 3 GB server
that's roughly 30%, so it isn't idle. On a 12 GB server it would be ~8%, which looks idle.
Check it any time with `free -m` (used ÷ total should stay above 20%). Upgrading the account to
*Pay As You Go* also stops reclaiming; Always Free resources stay free on it, but you'd be
billed for anything you create beyond them.

When the instance shows **Running**, copy its **Public IP address**.

## 3. Connect from your Windows PC

Open **PowerShell** and run (use your key's real file name and the server's IP):

```powershell
# One time: Windows refuses keys that other accounts can read.
icacls "$HOME\Downloads\ssh-key-2026-12-10.key" /inheritance:r
icacls "$HOME\Downloads\ssh-key-2026-12-10.key" /grant:r "$($env:USERNAME):(R)"

ssh -i "$HOME\Downloads\ssh-key-2026-12-10.key" ubuntu@YOUR.SERVER.IP
```

Type `yes` the first time. You're now on the server (the prompt says `ubuntu@genius-bot`).

## 4. Let the server read the private GitHub repo

On the server:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

Copy the line it prints. On GitHub: **punkgenius84/genius-bot → Settings → Deploy keys →
Add deploy key**. Title `oracle server`, paste the key, leave **Allow write access** unchecked,
**Add key**. Then on the server:

```bash
git clone git@github.com:punkgenius84/genius-bot.git ~/genius-bot
```

(Type `yes` when it asks about github.com's fingerprint.)

## 5. Install

```bash
bash ~/genius-bot/deploy/install.sh
```

This installs Python, the bot's packages and the search model, and registers the bot as a
service that restarts itself if it crashes and starts again after a reboot. It takes a few minutes.

## 6. Add your settings

```bash
sudo nano /opt/genius-bot/.env
```

Delete what's there and paste the contents of the `.env` from your PC
(`Desktop\waynes_world_after_dark\.env`), then add your AI keys (step 7). Save with
**Ctrl+O, Enter**, exit with **Ctrl+X**.

## 7. AI keys (free)

| Key | Where | Notes |
|---|---|---|
| `GEMINI_API_KEY` | aistudio.google.com → **Get API key** → **Create API key** → **in a new project** | Use a **new project**, not the intel bot's. Gemini free limits are per project, so sharing would split the quota. |
| `GROQ_API_KEY` | console.groq.com → **API Keys** → **Create API Key** | Backup when Gemini is busy. |

Either key alone works; both is best. Add them to `.env` like:

```
GEMINI_API_KEY=paste_here
GROQ_API_KEY=paste_here
```

## 8. Start it

**Stop the bot on your PC first.** Then on the server:

```bash
sudo systemctl start genius-bot
journalctl -u genius-bot -f
```

You should see `Logged in as Genius Bot`, a `[SECURITY] Monitor: ON` line, an `[IMAGES]` line and
`[AI] ON | chain: …`. Press **Ctrl+C** to stop watching the log (the bot keeps running).

In Discord, run **`/genius-check test_ai:True`**. Everything should show ✅.

---

## Everyday commands (on the server)

| Do this | Command |
|---|---|
| Update to the latest version from GitHub | `bash ~/genius-bot/deploy/update.sh` |
| Is it running? | `sudo systemctl status genius-bot` |
| Watch the live log | `journalctl -u genius-bot -f` |
| Last 100 log lines | `journalctl -u genius-bot -n 100` |
| Restart | `sudo systemctl restart genius-bot` |
| Stop | `sudo systemctl stop genius-bot` |
| Edit settings | `sudo nano /opt/genius-bot/.env` then restart |
| Memory use (keep above 20%) | `free -m` |

## If something goes wrong

- **Bot offline in Discord:** `sudo systemctl status genius-bot`. If it says *failed*, read
  `journalctl -u genius-bot -n 100`. A bad token shows as `LoginFailure`.
- **Two answers to every question:** the PC copy is still running. Close it.
- **Oracle email about an idle instance:** check `free -m`; if memory use is under 20%, resize the
  instance smaller (Instance → *Edit* → shape) or upgrade to Pay As You Go.
- **Server stopped by Oracle:** console → Compute → Instances → **Start**. The bot starts itself.
- **Back to the PC for a while:** `sudo systemctl stop genius-bot` on the server, then run
  `python bot.py` on the PC as before.
