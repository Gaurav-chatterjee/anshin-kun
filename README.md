# Anshin care (安心 care) — AI Elder Care Companion

> **"Anshin" means peace of mind.**
> A fully on-device AI safety companion for elderly people living alone — powered entirely by Liquid AI LFM2.5 models.

## DEMO

https://github.com/user-attachments/assets/0c5d0b63-c636-4a05-9f84-e58276268f71

---

## The Problem

Over **7 million elderly people** in Japan live completely alone. Falls, medical emergencies, missed medications, and silent deterioration of mental health go unnoticed until it's too late. Families who live far away have no reliable, privacy-respecting window into their loved one's daily condition.

Existing solutions are either:
- Too complex for elderly users (smartphone apps, wearables)
- Privacy-invasive (constant camera monitoring)
- Reactive only (call buttons that require the person to know they need help)

---

## What Anshin-kun Does

Anshin-kun is a **proactive, voice-first daily companion** that runs entirely on-device on a local PC. It checks in with elderly users twice a day, listens when they need to talk, detects health risk from natural conversation, and silently alerts family via LINE when something is wrong — **without the user having to do anything special.**

### Core Features

| Feature | How it works |
|---|---|
| **Morning & Evening Check-in** | 5-question voice routine (tap + PTT). LFM2.5 assesses health score (0–1). Family gets LINE alert if score ≤ 0.5 |
| **"I need to log"** | Free-form voice conversation. LFM2.5 evaluates the full dialogue for risk score. Sends first-aid speech to user + LINE alert to family if risk > 0.5 |
| **Emergency SOS** | Baby-pink hexagon button on home screen. Hold 2 seconds → sends instant LINE message to family |
| **Medicine Reminders** | In-app modal + audio chime + browser notification at every scheduled medicine time |
| **Morning/Evening Reminders** | Aligned to wall-clock minutes. Green banner + two-tone chime + speech alert |
| **Weekly Family Report** | One-tap sends a 7-day LFM-summarised health report to family LINE group |
| **Full Bilingual** | English and Japanese, switchable at any time |

---

## Why Liquid AI LFM2.5

Every piece of intelligence in this app runs on **Liquid AI's LFM2.5 models locally** — no cloud, no API calls for core logic:

| Model | Role |
|---|---|
| **LFM2.5-1.2B-Instruct** | Triage severity classification, daily health assessment, conversation risk scoring, weekly summary generation |
| **LFM2.5-Audio-1.5B** | English ASR (speech-to-text for voice input) and TTS (text-to-speech for spoken responses) |
| **LFM2.5-Audio-1.5B-JP** | Japanese ASR and TTS |

All three models run with `local_files_only=True` — **zero data leaves the device** for any AI inference. The only external calls are optional LINE notifications to the family.

---

## Design Principles

1. **Bridge to humans, never a replacement.** Every serious event pulls a real person in. The AI never becomes the elder's only relationship.
2. **Maximum one follow-up question.** A scared or confused elderly person cannot handle an interview.
3. **Tone is always warm, calm, and short.** Simple sentences. No medical jargon. Never alarming.
4. **Fail safe always escalates UP.** If the model output cannot be parsed, default to HIGH severity and recommend emergency services.
5. **Fully offline.** All inference, storage, and logic runs on-device.

---

## Tech Stack

```
Backend:   Python 3.11+, FastAPI, SQLite, uvicorn
AI:        LiquidAI/LFM2.5-1.2B-Instruct  (text — triage, health, risk, summary)
           LiquidAI/LFM2.5-Audio-1.5B      (English voice)
           LiquidAI/LFM2.5-Audio-1.5B-JP   (Japanese voice)
Frontend:  Single HTML file, Vanilla JS, Web Speech API
Alerts:    LINE Messaging API (push to family group)
Storage:   SQLite (anshin.db — single file, no server)
```

---

## Project Structure

```
Anshin_V2/
├── anshin-kun/
│   ├── main.py              # FastAPI app — 19 REST endpoints
│   ├── triage.py            # LFM severity classifier (system prompt + 6 few-shots)
│   ├── chat_model.py        # LFM2.5-1.2B-Instruct loader + inference
│   ├── audio.py             # LFM2.5-Audio ASR / TTS / interleaved chat
│   ├── database.py          # SQLite schema + all query helpers
│   ├── frontend/
│   │   └── index.html       # Complete single-page app (390px, mobile-first)
│   └── requirements.txt
├── alert_and_report/
│   ├── health_assesment_daily_alert.py   # Daily check-in → health_score → LINE
│   ├── log_assessment_alert.py           # Conversation → risk_score → LINE + first aid
│   ├── weekly_notification.py            # 7-day SQL summary → LFM → LINE
│   ├── emergency_alert.py                # Emergency keyword classifier
│   ├── send_line_alert.py                # LINE Messaging API wrapper
│   └── chat_model.py                     # Shared LFM loader
├── models/
│   ├── LFM2.5-1.2B-Instruct/            # Text model weights
│   ├── LFM2.5-Audio-1.5B/               # English audio model weights
│   └── LFM2.5-Audio-1.5B-JP/            # Japanese audio model weights
├── ARCHITECTURE.md                        # Full system diagrams (Mermaid)
└── DEMO.md                                # Demo walkthrough for judges
```

---

## Risk Score System

Every user interaction produces a numeric risk score from LFM2.5:

| Trigger | Model Output | Threshold | Action |
|---|---|---|---|
| Morning/Evening check-in | `health_score` (0–1) | ≤ 0.5 → alert | LINE message to family |
| Voice session ("I need to log") | `risk_score` (0–1) | > 0.5 → alert | First-aid speech to user + LINE to family |
| Text triage | Severity mapped to score | HIGH=0.9, MED=0.5, LOW=0.1 | Stored in `triage_logs` |

---

## Key API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/checkin` | Save daily check-in + LFM health assessment + LINE alert |
| `POST` | `/triage` | Classify spoken text severity via LFM |
| `POST` | `/log` | Log voice session + LFM risk assessment + LINE alert |
| `POST` | `/emergency/sos` | Instant LINE SOS to family |
| `POST` | `/report/weekly` | 7-day LFM summary → LINE |
| `POST` | `/asr` | WAV → text (LFM2.5-Audio) |
| `POST` | `/tts` | Text → WAV (LFM2.5-Audio) |
| `POST` | `/voice/chat` | End-to-end voice conversation (WAV → WAV) |
| `PUT` | `/schedule/{id}` | Update medicine |
| `DELETE` | `/schedule/{id}` | Delete medicine |

---

## Model Downloads

Anshin-kun runs entirely on-device using three Liquid AI LFM2.5 models. Download them before starting the server.

| Model | Role | HuggingFace Link |
|---|---|---|
| **LFM2.5-1.2B-Instruct** | Text triage, health scoring, conversation risk, weekly summaries | [LiquidAI/LFM2.5-1.2B-Instruct](https://huggingface.co/LiquidAI/LFM2.5-1.2B-Instruct) |
| **LFM2.5-Audio-1.5B** | English ASR (speech-to-text) and TTS (text-to-speech) | [LiquidAI/LFM2.5-Audio-1.5B](https://huggingface.co/LiquidAI/LFM2.5-Audio-1.5B) |
| **LFM2.5-Audio-1.5B-JP** | Japanese ASR and TTS | [LiquidAI/LFM2.5-Audio-1.5B-JP](https://huggingface.co/LiquidAI/LFM2.5-Audio-1.5B-JP) |

### Automatic Download (Recommended)

```bash
pip install huggingface_hub
python download_model.py        # downloads all three models
```

Or download individual models:
```bash
python download_model.py text   # text instruct model only
python download_model.py en     # English audio model only
python download_model.py ja     # Japanese audio model only
```

Models are saved into the `models/` directory and loaded with `local_files_only=True` — no data ever leaves your device during inference.

---

## Setup & Run

See **[DEMO.md](DEMO.md)** for full setup and demo walkthrough.

Quick start:
```powershell
cd anshin-kun
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
# Open http://localhost:8000/ui/
```
