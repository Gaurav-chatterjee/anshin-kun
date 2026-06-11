# 安心くん — Anshin-kun

Fully offline, on-device AI safety companion for elderly Japanese people living alone.
Runs on AMD Ryzen AI PC using Liquid AI's LFM2.5 models. No data ever leaves the device.

## Quick start

```bash
# 1 — Install
pip install -r requirements.txt

# 2 — Run with mock backend (no model download needed)
uvicorn main:app --reload --port 8000

# 3 — Seed demo data (7 days of realistic check-ins, triage events, contacts)
python seed_demo.py

# 4 — Open frontend
#   Chrome/Edge: open frontend/index.html directly
#   Or visit http://localhost:8000/ui/
```

## Backends

| Env var | What it does |
|---|---|
| `ANSHIN_BACKEND=mock` (default) | Rule-based responses, instant, no GPU needed |
| `ANSHIN_BACKEND=hf` | Downloads and runs `LiquidAI/LFM2.5-1.2B-JP-202606` via HuggingFace |
| `ANSHIN_MODEL_ID=<id>` | Override the HF model ID |
| `ANSHIN_WANDB=1` | Enable Weights & Biases Weave tracing |

```bash
# Real LFM2.5 model
ANSHIN_BACKEND=hf uvicorn main:app --reload --port 8000

# With W&B tracing
ANSHIN_WANDB=1 ANSHIN_BACKEND=hf uvicorn main:app --reload --port 8000

# Reset database
del anshin.db && python seed_demo.py
```

## Wake words (Web Speech API)

| Phrase | Action |
|---|---|
| "Anshin-kun" / "あんしんくん" | Wake and start listening |
| "Anshin-kun, tasukete" / "たすけて" | Emergency triage immediately |
| "Anshin-kun, ohayou" / "おはよう" | Morning routine (5 steps) |
| "Anshin-kun, oyasumi" / "おやすみ" | Night routine (5 steps) |
| "Anshin-kun, daijoubu?" / "だいじょうぶ" | Quick wellness check |

## Demo moments

1. Wake word → avatar pulses → elder speaks → triage result
2. "めまいがして、立てません" → HIGH → red 119 button
3. Family screen → "送信待ち" badge from seeded pending alert
4. Disable Wi-Fi → app still works (fully offline)
5. Home screen → latency panel shows "On-device: Xms avg"

## Project structure

```
main.py          FastAPI app + all endpoints
triage.py        System prompt, few-shot examples, parse + fail-safe
llm.py           mock / hf backends, swappable via env var
database.py      SQLite schema + all query helpers
seed_demo.py     Seeds 7 days of demo data
frontend/
  index.html     Complete single-page app (vanilla JS, Web Speech API)
requirements.txt
anshin.db        Created on first run (gitignore this)
```
