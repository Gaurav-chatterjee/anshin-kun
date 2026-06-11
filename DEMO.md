# Anshin-kun — Demo Guide

> This guide walks judges and evaluators through setting up and demonstrating every feature of Anshin-kun.

---

## Prerequisites

| Requirement | Details |
|---|---|
| Python | 3.11 or higher |
| RAM | 8 GB minimum (16 GB recommended for audio models) |
| Disk | ~8 GB for all three LFM2.5 model weights |
| Browser | Chrome or Edge (required for Web Speech API) |
| Microphone | Required for voice features |
| LINE account | Optional — needed only to see family alerts delivered |

---

## 1. Installation

```powershell
# From the repo root
cd anshin-kun
pip install -r requirements.txt
```

---

## 2. Model Weights

From the root `Anshin Care/` directory, run the single download script:

```bash
pip install huggingface_hub
python download_model.py          # downloads all three models
```

Or download individually:

```bash
python download_model.py text     # text instruct model only
python download_model.py en       # English audio model only
python download_model.py ja       # Japanese audio model only
```

Models are saved under `models/`:

```
models/
├── LFM2.5-1.2B-Instruct/      ← text model (triage, health assessment, risk scoring)
├── LFM2.5-Audio-1.5B/         ← English voice (ASR + TTS)
└── LFM2.5-Audio-1.5B-JP/      ← Japanese voice (ASR + TTS)
```

The text model loads at startup. Audio models load lazily on first voice call.

---

## 3. Start the Server

```powershell
cd anshin-kun
uvicorn main:app --reload --reload-dir ..\alert_and_report --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000/ui/** in Chrome or Edge.

> ⚠️ Must use `localhost` — the Web Speech API and Web Notifications require a secure origin. `127.0.0.1` also works. IP addresses do not.

---

## 4. First Run — Profile Setup

On first launch the app shows the **Setup screen**:

1. Enter a name (e.g. `Gaurav`)
2. Set age and any medical conditions (optional)
3. Set morning reminder time (e.g. `08:00`) and evening time (e.g. `20:00`)
4. Choose language: **JP** or **EN**
5. Tap **Save & get started →**

The browser will prompt for **notification permission** — click Allow.

---

## 5. Demo Walkthrough

### Feature 1 — Morning Check-in

**What it shows:** Voice-first daily health check-in powered by LFM2.5-1.2B-Instruct

1. Tap **Morning Check-in** on the home screen
2. The app speaks each question aloud
3. Q1–Q4: tap one of the large answer buttons (sleep quality, physical state, meals, mood)
4. Q5: hold the **PTT button** and speak a free-form answer (e.g. *"I have a slight headache today"*)
5. The app submits the check-in to `/checkin`
6. LFM2.5 evaluates a `health_score` (0–1) in the background
7. If score ≤ 0.5, a LINE alert is sent to the family group automatically

**What to watch:** Check the server console for the health score and LINE status.

---

### Feature 2 — "I Need to Log" (Voice Session)

**What it shows:** Free-form voice conversation with LFM risk assessment

1. Tap **I need to log** on the home screen
2. Speak naturally — describe a concern, pain, or daily event
3. The AI responds (via LFM2.5-Audio TTS or browser TTS)
4. Continue the conversation for 1–2 turns
5. Tap **← Back** to end the session
6. The full conversation is evaluated by LFM2.5 for `risk_score`
7. If risk > 0.5:
   - A first-aid message is spoken aloud to the user
   - A LINE alert is sent to the family

**Demo script:** Say *"I fell near the stairs and my knee hurts a lot"* — this should trigger a high risk score and first-aid overlay.

---

### Feature 3 — Emergency SOS Button

**What it shows:** Instant one-touch family alert

1. On the home screen, find the **baby-pink hexagon** button at the bottom
2. Press and hold for **2 seconds** — it fills red as you hold
3. On release after 2 seconds: LINE message sent instantly
4. Button turns green and shows "Message sent to your loved ones!"

**LINE message sent:** *"This is Anshin Care. IT'S AN EMERGENCY, PLEASE REACH OUT TO ME OR COME AND SEE ME!"*

---

### Feature 4 — Medicine Reminders

**What it shows:** Scheduled medication alerts with audio

1. Go to **Medicine** tab (bottom nav)
2. Tap **+ Add medicine**
3. Enter: Name = `Blood Pressure Pill`, Dose = `1 tablet`, Times = set to 2 minutes from now
4. Save
5. Wait for the scheduled time — the app plays a **two-tone chime** and shows a teal medicine alert modal
6. The modal lists the medicine name, dose, and scheduled time
7. Tap **✓ Got it!** to dismiss

---

### Feature 5 — Morning / Evening Reminders

**What it shows:** Wall-clock-aligned push notifications + in-app banner

Set the profile morning or evening time to 2 minutes from now, then wait. At the exact minute:
- A **two-tone chime** plays (AudioContext — works even from timer)
- A **green banner** appears at the top of the screen with the reminder message
- A browser notification fires (if permission was granted)
- Tap **Start Check-in →** to launch the routine — the reminder message is spoken aloud

---

### Feature 6 — Weekly Family Report

**What it shows:** LFM-generated 7-day health summary → LINE

1. Go to **Profile** (bottom nav)
2. Tap **Send Weekly Report to LINE**
3. The app queries the last 7 days of check-in data from SQLite
4. LFM2.5-1.2B-Instruct generates a warm, family-friendly summary
5. The summary is pushed to the family LINE group
6. Status shows "✓ Weekly report sent to LINE!"

---

### Feature 7 — Medicine Edit & Delete

**What it shows:** Full medicine management

1. Go to the **Medicine** tab
2. Each card shows **✏️ Edit** and **🗑 Delete** buttons
3. Tap Edit → form pre-fills with existing data, save button changes to "Update"
4. Tap Delete → confirmation dialog → medicine removed

---

### Feature 8 — Bilingual Switch

1. Tap **JP** / **EN** toggle at the top of the home screen
2. All UI text, check-in questions, reminder messages, and spoken output switch language immediately

---

## 6. Architecture Highlights for Judges

### On-Device Privacy
- All LFM2.5 inference runs locally (`local_files_only=True`)
- SQLite database is a single local file
- The only external network calls are LINE push notifications

### LFM2.5 Models Used

| Model | Usage in this app |
|---|---|
| `LFM2.5-1.2B-Instruct` | Triage (symptom → severity JSON), daily health scoring, conversation risk scoring, weekly report generation |
| `LFM2.5-Audio-1.5B` | English speech recognition (PTT → text), text-to-speech for AI responses |
| `LFM2.5-Audio-1.5B-JP` | Japanese speech recognition and TTS |

### Risk Score Pipeline
```
User speaks → LFM2.5 evaluates → risk_score (0.0–1.0)
                                        │
                              ┌─────────┴──────────┐
                           ≤ 0.5                 > 0.5
                        No alert          First-aid speech to user
                                          LINE alert to family
```

### Fail-Safe Design
If LFM output cannot be parsed as valid JSON → automatic HIGH severity escalation. The app never silently fails on health-critical input.

---

## 7. Troubleshooting

| Issue | Fix |
|---|---|
| No speech output | Use Chrome/Edge on `localhost`. Check that no other tab is playing audio. |
| Microphone not working | Use `http://localhost:8000/ui/` not an IP address. Grant mic permission. |
| LINE alerts not received | Check that `CHANNEL_ACCESS_TOKEN` and group ID in `send_line_alert.py` are valid. |
| Model slow to respond | First inference loads weights into memory — subsequent calls are faster. |
| Medicine alert not appearing | Verify times are in `HH:MM` format with comma separation (e.g. `08:00, 21:00`). |
| Audio model not loading | Check `models/LFM2.5-Audio-1.5B/` path exists. The app gracefully falls back to browser TTS. |

---

## 8. Database Inspection

```powershell
cd anshin-kun
sqlite3 anshin.db

# View today's check-ins
SELECT date, routine, risk_score FROM daily_checkin ORDER BY id DESC LIMIT 10;

# View triage log with risk scores
SELECT timestamp, checkin_type, risk_level, risk_score FROM triage_logs ORDER BY id DESC LIMIT 10;

# View medicine schedule
SELECT medicine_name, scheduled_time FROM medicine_schedule;
```

---

## 9. Environment Variables (Optional)

| Variable | Effect |
|---|---|
| `ANSHIN_WANDB=1` | Enable Weights & Biases tracing for LFM inference |
