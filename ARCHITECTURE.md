# Anshin-kun (安心くん) — Architecture

> Fully offline AI safety companion for elderly users. Runs on-device using Liquid AI LFM2.5 models.

---

## 1. System Overview

```mermaid
graph TB
    subgraph Device["On-Device (AMD Ryzen AI PC)"]
        subgraph FE["Frontend — index.html (Vanilla JS, 390px SPA)"]
            UI_SCREENS["8 Screens\nSetup · Home · Listening · Result\nCheck-in · History · Medicine · Family"]
            OVERLAYS["2 Overlays\nMedicine Alert · First Aid"]
            WAKE["Background Wake Word\n(SpeechRecognition, continuous)"]
            MED_POLL["Medicine Reminder\n(poll /schedule every 60s)"]
        end

        subgraph BE["Backend — FastAPI on :8000"]
            MAIN["main.py\n19 REST endpoints"]
            TRIAGE["triage.py\nSeverity classifier\n(system prompt + 6 few-shots)"]
            CHAT["chat_model.py\nLFM2.5-1.2B-Instruct\n(local_files_only)"]
            LLM["llm.py\nWeekly summary only\n(mock | HF backend)"]
            AUDIO["audio.py\nASR + TTS + interleaved chat\n(lazy-loaded on first call)"]
            DB[("anshin.db\nSQLite\n8 tables")]

            subgraph ALERT["alert_and_report/"]
                HA["health_assesment_daily_alert.py\nhealth_score 0→1"]
                LA["log_assessment_alert.py\nrisk_score 0→1"]
                EA["emergency_alert.py\nkeyword classifier\n(not called from main.py)"]
                WN["weekly_notification.py\n7-day summary + LINE send"]
                SL["send_line_alert.py\nLINE REST API\n(hardcoded group + token)"]
            end
        end

        subgraph MODELS["models/ (local weights)"]
            M_TEXT["LFM2.5-1.2B-Instruct\ntext generation"]
            M_EN["LFM2.5-Audio-1.5B\nEnglish ASR / TTS"]
            M_JP["LFM2.5-Audio-1.5B-JP\nJapanese ASR / TTS"]
        end
    end

    subgraph EXT["External (optional)"]
        LINE["LINE Messaging API\napi.line.me/v2/bot/message/push"]
        WB["Weights & Biases\nOperation tracing\n(ANSHIN_WANDB=1)"]
    end

    UI_SCREENS -->|HTTP fetch| MAIN
    WAKE -->|triggers| UI_SCREENS
    MED_POLL -->|GET /schedule| MAIN

    MAIN --> TRIAGE
    MAIN --> AUDIO
    MAIN --> DB
    MAIN --> HA
    MAIN --> LA
    MAIN --> WN

    TRIAGE --> CHAT
    HA --> CHAT
    LA --> CHAT
    WN --> CHAT
    CHAT --> M_TEXT

    LLM -->|only /summary/weekly| M_TEXT
    AUDIO --> M_EN
    AUDIO --> M_JP

    HA -->|health_score ≤ 0.5| SL
    LA -->|risk_score > 0.5| SL
    WN --> SL
    MAIN -->|POST /emergency/sos| SL
    SL --> LINE

    MAIN -->|ANSHIN_WANDB=1| WB
```

---

## 2. Frontend Screens & Navigation

```mermaid
stateDiagram-v2
    [*] --> SETUP: First run (no profile)
    [*] --> HOME: Profile exists

    SETUP --> HOME: saveSetup() → POST /profile

    HOME --> CHECKIN_MORNING: "Morning Check-in" button
    HOME --> CHECKIN_NIGHT: "Evening Check-in" button
    HOME --> LISTENING: "ログを記録する" button
    HOME --> HISTORY: nav tap → GET /history
    HOME --> MEDICINE: nav tap → GET /schedule
    HOME --> FAMILY: nav tap → GET /contacts
    HOME --> SETUP: Profile nav tap

    LISTENING --> RESULT_TRIAGE: browser SR → POST /triage
    LISTENING --> RESULT_VOICE: LFM2.5-Audio → POST /voice/chat
    LISTENING --> HOME: Cancel

    RESULT_TRIAGE --> LISTENING: "Speak Again" (session active)
    RESULT_TRIAGE --> HOME: endSession() → POST /log → assess_log_risk
    RESULT_VOICE --> LISTENING: "Speak Again"
    RESULT_VOICE --> HOME: endSession() → POST /log

    CHECKIN_MORNING --> CHECKIN_MORNING: Q1–Q4 tap answers
    CHECKIN_MORNING --> CHECKIN_MORNING: Q5 PTT voice / text
    CHECKIN_MORNING --> HOME: _finishCheckin() → POST /checkin

    CHECKIN_NIGHT --> CHECKIN_NIGHT: Q1–Q4 tap answers
    CHECKIN_NIGHT --> CHECKIN_NIGHT: Q5 PTT voice / text
    CHECKIN_NIGHT --> HOME: _finishCheckin() → POST /checkin

    HOME --> HOME: Wake word triggers routing
```

---

## 3. Two Audio Paths (LFM2.5-Audio vs Browser SR)

```mermaid
flowchart TD
    A([User taps 'ログを記録する']) --> B{LFM2.5-Audio\nmodel ready?}

    B -->|Yes\naudioStatus=true| C["Record WAV\n(AudioRecorder / MediaRecorder)"]
    C --> D["POST /voice/chat\n(WAV file)"]
    D --> E["LFM2.5-Audio\ngenerate_interleaved()"]
    E --> F["Returns WAV audio +\nX-Transcript header"]
    F --> G["Play WAV response\nShow transcript in Result"]

    B -->|No\nfallback| H["Web SpeechRecognition\n(browser built-in)"]
    H --> I["Transcript text"]
    I --> J["POST /triage\n{text, language}"]
    J --> K["triage.py → chat_model.py\n→ LFM2.5-1.2B-Instruct"]
    K --> L["JSON: severity, spoken_reply,\ncall_emergency, family_alert"]
    L --> M["Show Result screen\nspeak() via POST /tts or SpeechSynthesis"]

    G --> N{Session ended?}
    N -->|Yes| O["POST /log\n{conversation dict}"]
    O --> P["assess_log_risk()\n→ risk_score 0→1"]
    P -->|risk_score > 0.5| Q["send_line_alert()\nLINE family alert"]
    P -->|alert_needed| R["First Aid overlay\nspoken aloud"]
```

---

## 4. Check-in Flow (Morning / Night)

```mermaid
sequenceDiagram
    actor User
    participant UI as Frontend
    participant API as FastAPI
    participant HA as health_assesment_daily_alert
    participant LFM as LFM2.5-1.2B-Instruct
    participant LINE as LINE API

    User->>UI: Taps Morning / Night check-in
    loop 5 Questions (Q1–Q4: tap buttons, Q5: PTT)
        UI->>User: Speaks question aloud (SpeechSynthesis)
        User->>UI: Taps answer button (Q1–Q4)
        note over UI,User: Q5 only — voice / text input
        UI->>API: POST /asr (WAV) [if LFM2.5-Audio ready]
        API-->>UI: {"text": "..."}
        UI->>API: POST /triage {text, language}
        API-->>UI: {severity, spoken_reply}
        UI->>User: Speaks AI reply (Q5 only)
    end

    UI->>API: POST /checkin {routine, sleep_quality, physical_state,\nate_meals, mood, medicine_taken,\nsocial_contact, concern_flagged, raw_transcript}
    API->>HA: assess_health_risk(checkin_data)
    HA->>LFM: generate_lfm_response(json, system_prompt)
    LFM-->>HA: {health_score, guardian_contact_needed, guardian_message}
    alt health_score ≤ 0.5
        HA->>LINE: send_line_alert(hardcoded_group_id, guardian_message)
    end
    HA-->>API: (assessment, line_status, line_response)
    API->>API: save_checkin(checkin_data + risk_score)
    API-->>UI: {saved, health_assessment, line_alert_status}
```

---

## 5. Triage Classification Flow

```mermaid
flowchart TD
    A([User text input]) --> B["triage.py\ntriage(text, language)"]
    B --> C["Build messages:\nsystem_prompt + lang_enforce\n+ 6 few-shot examples\n+ user message"]
    C --> D["generate_lfm_chat_response(messages)\nchat_model.py"]
    D --> E["LFM2.5-1.2B-Instruct\n../models/LFM2.5-1.2B-Instruct\ntemperature=0.2, top_k=80\ndo_sample=True, max_new_tokens=256"]
    E --> F{JSON parse\nsucceeds?}

    F -->|Fail| G["FAILSAFE response\nseverity=HIGH\ncall_emergency=true"]
    F -->|OK| H{severity}

    H -->|LOW| I["Reassure\nno family alert\noptional follow-up Q"]
    H -->|MEDIUM| J["Acknowledge\nfamily_alert set\ncall_emergency=false"]
    H -->|HIGH| K["Call 119\nfamily_alert set\ncall_emergency=true\nno follow-up Q"]

    K --> L["main.py:\nset_family_alerts(message)\n→ UPDATE family_contact\nSET alert_pending=msg"]
    J --> L

    style G fill:#ff4444,color:#fff
    style K fill:#ff4444,color:#fff
    style I fill:#2e7d32,color:#fff
    style J fill:#e65100,color:#fff
```

---

## 6. Alert & Notification Paths

```mermaid
graph LR
    subgraph triggers["Trigger Events"]
        T1["POST /checkin\n(morning / night routine)"]
        T2["POST /log\n(voice session ends)"]
        T3["POST /emergency/sos\n(hold SOS button 2s)"]
        T4["POST /report/weekly\n(manual button in Profile)"]
    end

    subgraph processors["Processors"]
        P1["health_assesment_daily_alert.py\nhealth_score ≤ 0.5 → alert"]
        P2["log_assessment_alert.py\nrisk_score > 0.5 → alert"]
        P3["main.py → send_line_alert()\nhardcoded SOS message"]
        P4["weekly_notification.py\n7-day SQL query → LFM summary"]
    end

    subgraph line["LINE Messaging API"]
        SL["send_line_alert()\ngroup: C7cb121153ac22a689530bfba63b2370d\nBearer token hardcoded"]
    end

    T1 --> P1 --> SL
    T2 --> P2 --> SL
    T3 --> P3 --> SL
    T4 --> P4 --> SL
    SL --> LINE_API["api.line.me\n/v2/bot/message/push"]
```

---

## 7. Database Schema

```mermaid
erDiagram
    triage_logs {
        int id PK
        datetime timestamp
        text checkin_type
        text user_message
        text risk_level
        real risk_score
        text ai_initiation
        text family_alert_msg
        text line_flag
        int line_msg_send_status
    }

    daily_checkin {
        int id PK
        text date
        text routine
        text sleep_quality
        text physical_state
        text medicine_taken
        text ate_meals
        text mood
        text social_contact
        text concern_flagged
        text raw_transcript
        real risk_score
        datetime created_at
    }

    medicine_schedule {
        int id PK
        text medicine_name
        text medicine_name_jp
        text scheduled_time
        text instruction
    }

    family_contact {
        int id PK
        text name
        text relationship
        text line_group_id
        text alert_pending
        text last_alerted
    }

    user_profile {
        int id PK
        text name
        int age
        text conditions
        text morning_time
        text evening_time
        text language
        datetime updated_at
    }

    cron_jobs {
        int cron_job_id PK
        text job_name
        text job_type
        text job_context
        text cron_expression
        int priority
        int retry_flag
        datetime created_at
    }

    cron_job_execute_logs {
        int id PK
        int cron_job_id FK
        text status
        datetime started_at
        datetime finished_at
        text message
    }

    cron_job_execute_logs }o--|| cron_jobs : "references"
```

---

## 8. Model Loader Map

| Module | Model | Loading | Used By |
|--------|-------|---------|---------|
| `chat_model.py` | `../models/LFM2.5-1.2B-Instruct` | `local_files_only=True`, CPU, float32 | `triage.py`, `health_assesment_daily_alert.py`, `log_assessment_alert.py`, `emergency_alert.py`, `weekly_notification.py` |
| `llm.py` | mock keywords OR `LiquidAI/LFM2.5-1.2B-JP-202606` (HF) | env `ANSHIN_BACKEND` | `/summary/weekly` endpoint only |
| `audio.py` | `models/LFM2.5-Audio-1.5B` (EN) / `models/LFM2.5-Audio-1.5B-JP` (JP) | lazy, CPU | `/asr`, `/tts`, `/voice/chat` |

---

## 9. REST API Reference

| Method | Path | Handler | Description |
|--------|------|---------|-------------|
| POST | `/triage` | triage.py → chat_model.py | Classify symptom severity |
| GET | `/history` | DB query | Last N triage_logs |
| GET/POST | `/schedule` | DB | Medicine list / add |
| GET | `/checkin/today` | DB | Today's morning + night records |
| POST | `/checkin` | assess_health_risk → DB | Save routine + health assessment |
| GET/POST | `/contacts` | DB | Family contacts list / add |
| GET | `/alerts` | DB | Contacts with alert_pending |
| GET/POST | `/profile` | DB | User profile |
| POST | `/log` | assess_log_risk → DB | Log voice session + risk check |
| POST | `/summary/weekly` | llm.py | Generate bilingual summary (no LINE) |
| POST | `/emergency/sos` | send_line_alert | Hardcoded SOS → LINE |
| POST | `/report/weekly` | weekly_notification.py | 7-day summary → LINE |
| GET | `/latency/stats` | DB count | Stub (returns 0ms) |
| GET | `/audio/status` | audio.py | Check if model weights present |
| POST | `/asr` | audio.py transcribe | WAV → text |
| POST | `/tts` | audio.py synthesize | Text → WAV 24kHz |
| POST | `/voice/chat` | audio.py interleaved | WAV → WAV + X-Transcript |

---

## 10. Frontend Wake Word Routing

```mermaid
flowchart TD
    A([SpeechRecognition continuous\nruns in background on Home screen]) --> B{Transcript contains\nwake word?}
    B -->|No| A
    B -->|Yes: 'anshin' / 'あんしん'| C{Follow-up phrase}

    C -->|tasukete / たすけて / help| D["processText()\n→ POST /triage\n→ HIGH likely"]
    C -->|ohayou / おはよう / good morning| E["startCheckin('morning')"]
    C -->|oyasumi / おやすみ / good night| F["startCheckin('night')"]
    C -->|anything else| G["startListening()\nLog session"]

    D --> H["Show Result screen\ncall_emergency=true → 119 button"]
    E --> I["5-question morning routine"]
    F --> J["5-question night routine"]
    G --> K["Record → POST /voice/chat\nor Browser SR → POST /triage"]
```

---

## 11. Medicine Reminder System

```mermaid
flowchart LR
    A["setInterval\nevery 60 seconds"] --> B["GET /schedule\nfetch medicines"]
    B --> C{Current HH:MM\nin medicine.scheduled_time?}
    C -->|No| A
    C -->|Yes, unseen today| D["Show modal overlay\n💊 Medicine Alert"]
    D --> E["Browser Notification API\n(if permission granted)"]
    D --> F["User taps '✓ Got it'"]
    F --> A
```
