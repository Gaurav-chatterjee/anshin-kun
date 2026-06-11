import io
import os
import sys
import json
from datetime import datetime, date
from typing import Optional, List

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Make alert_and_report importable before any local modules that depend on it
_alert_dir = os.path.join(os.path.dirname(__file__), '..', 'alert_and_report')
if _alert_dir not in sys.path:
    sys.path.insert(0, _alert_dir)

import database
import triage as triage_mod
from health_assesment_daily_alert import assess_health_risk
from weekly_notification import summarize_last_7_days_condition
from log_assessment_alert import assess_log_risk
from send_line_alert import send_line_alert

# Optional W&B tracing — gate behind env var
if os.environ.get("ANSHIN_WANDB") == "1":
    import weave
    weave.init("anshin-kun")
    triage_mod.triage = weave.op()(triage_mod.triage)

app = FastAPI(title="Anshin-kun", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)

database.init_db()

# Serve frontend at /
app.mount("/ui", StaticFiles(directory="frontend", html=True), name="frontend")


# ── Pydantic models ──

class TriageRequest(BaseModel):
    text: str
    language: str = "ja"


class LogRequest(BaseModel):
    # conversation: {"turn_1": {"user_msg": "...", "ai_response": "..."}, "turn_2": {...}, ...}
    conversation: dict
    language: str = "ja"


class MedicineRequest(BaseModel):
    name: str
    name_jp: Optional[str] = None
    dose: Optional[str] = None
    times: List[str]


class CheckinRequest(BaseModel):
    routine: str
    sleep_quality: Optional[str] = None
    physical_state: Optional[str] = None
    medicine_taken: Optional[str] = None
    ate_meals: Optional[str] = None
    mood: Optional[str] = None
    social_contact: Optional[str] = None
    concern_flagged: Optional[str] = None
    raw_transcript: Optional[str] = None


class ProfileRequest(BaseModel):
    name: str
    age: Optional[int] = None
    conditions: Optional[str] = None
    morning_time: str = "08:00"
    evening_time: str = "20:00"
    language: str = "ja"


class ContactRequest(BaseModel):
    name: str
    relationship: Optional[str] = None
    phone: Optional[str] = None


# ── Endpoints ──

_SEVERITY_SCORE = {"HIGH": 0.9, "MEDIUM": 0.5, "LOW": 0.1}


@app.post("/triage")
def post_triage(req: TriageRequest):
    result = triage_mod.triage(req.text, language=req.language)
    database.log_triage({
        "timestamp": datetime.utcnow().isoformat(),
        "input_text": req.text,
        "risk_score": _SEVERITY_SCORE.get(result.get("severity", "LOW"), 0.1),
        **result,
    })
    if result.get("call_emergency"):
        database.set_family_alerts(
            result.get("family_alert") or "緊急事態が発生しました。"
        )
    return result


@app.get("/history")
def get_history(limit: int = 7):
    return {"events": database.get_history(limit)}


@app.get("/schedule")
def get_schedule():
    return {"medicines": database.get_medicines()}


@app.post("/schedule")
def add_schedule(req: MedicineRequest):
    mid = database.add_medicine(req.name, req.name_jp or "", req.dose or "", req.times)
    return {"id": mid, "created": True}


@app.put("/schedule/{mid}")
def update_schedule(mid: int, req: MedicineRequest):
    database.update_medicine(mid, req.name, req.name_jp or "", req.dose or "", req.times)
    return {"updated": True}


@app.delete("/schedule/{mid}")
def delete_schedule(mid: int):
    database.delete_medicine(mid)
    return {"deleted": True}


@app.get("/checkin/today")
def checkin_today():
    return database.get_checkin_today(date.today().isoformat())


@app.post("/checkin")
def post_checkin(req: CheckinRequest):
    checkin_data = {"date": date.today().isoformat(), **req.dict()}
    user_name = database.get_profile().get("name") or "the user"

    try:
        assessment, line_status, line_response = assess_health_risk(checkin_data, user_name=user_name)
        checkin_data["risk_score"] = assessment.get("health_score")
    except Exception as e:
        assessment = {"error": str(e)}
        line_status = "ERROR"
        line_response = str(e)

    database.save_checkin(checkin_data)

    return {
        "saved": True,
        "health_assessment": assessment,
        "line_alert_status": line_status,
        "line_alert_response": line_response,
    }


@app.get("/contacts")
def get_contacts():
    return {"contacts": database.get_all_contacts()}


@app.get("/alerts")
def get_alerts():
    return {"pending": database.get_pending_alerts()}


@app.get("/profile")
def get_profile():
    return database.get_profile()


@app.post("/profile")
def post_profile(req: ProfileRequest):
    database.save_profile(req.dict())
    return {"saved": True}


@app.post("/log")
def log_voice_session(req: LogRequest):
    user_name = database.get_profile().get("name") or "the user"
    try:
        assessment, line_status, line_response = assess_log_risk(req.conversation, language=req.language, user_name=user_name)
    except Exception as e:
        assessment = {"error": str(e)}
        line_status = "ERROR"
        line_response = str(e)

    database.log_triage({
        "timestamp": datetime.utcnow().isoformat(),
        "input_text": json.dumps(req.conversation, ensure_ascii=False),
        "severity": "LOW",
        "checkin_type": "voice_session",
        "risk_score": assessment.get("risk_score") if isinstance(assessment, dict) else None,
    })

    return {
        "logged": True,
        "risk_assessment": assessment,
        "line_alert_status": line_status,
        "line_alert_response": line_response,
    }


@app.post("/contacts")
def add_contact(req: ContactRequest):
    cid = database.add_family_contact(req.name, req.relationship or "", req.phone or "")
    return {"id": cid, "created": True}


@app.post("/summary/weekly")
def weekly_summary():
    from llm import generate
    rows = database.get_last_7_days_checkins()
    if not rows:
        return {"summary_jp": "データがありません。", "summary_en": "No data available."}

    text = "\n".join(
        f"{r['date']} {r['routine']}: sleep={r.get('sleep_quality')}, "
        f"meals={r.get('ate_meals')}, medicine={r.get('medicine_taken')}, "
        f"social={r.get('social_contact')}, mood={r.get('mood')}, "
        f"concern={r.get('concern_flagged')}"
        for r in rows
    )

    messages = [
        {
            "role": "system",
            "content": (
                "You are Anshin-kun. Generate a warm, plain-language weekly family summary "
                "in Japanese AND English. Cover: sleep trend, meal adherence, medicine "
                "adherence, social contact days, mood pattern, any flags. "
                'Output JSON only: {"summary_jp": "...", "summary_en": "..."}'
            ),
        },
        {"role": "user", "content": text},
    ]
    raw = generate(messages)
    try:
        raw = raw.strip()
        start = raw.find("{")
        end = raw.rfind("}") + 1
        return json.loads(raw[start:end])
    except Exception:
        return {
            "summary_jp": f"今週の記録: {len(rows)} 件のチェックイン",
            "summary_en": f"This week: {len(rows)} check-ins recorded.",
        }


@app.post("/emergency/sos")
def emergency_sos():
    user_name = database.get_profile().get("name") or "your family member"
    msg = f"This is Anshin Care. {user_name} IS IN AN EMERGENCY. PLEASE REACH OUT OR COME AND SEE THEM IMMEDIATELY!"
    try:
        result = send_line_alert(os.environ.get("LINE_GROUP_ID", ""), msg)
        return {"sent": True, "line_status": result["status"]}
    except Exception as e:
        return {"sent": False, "error": str(e)}


@app.post("/report/weekly")
def weekly_line_report():
    user_name = database.get_profile().get("name") or "the user"
    try:
        message, line_status, line_response = summarize_last_7_days_condition(database.DB_PATH, user_name=user_name)
        return {
            "message": message,
            "line_alert_status": line_status,
            "line_alert_response": line_response,
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/latency/stats")
def latency_stats():
    return database.get_latency_stats()


# ── LFM2.5-Audio endpoints ──

@app.get("/audio/status")
def audio_status():
    """Returns whether each LFM2.5-Audio model's weights are fully present."""
    from audio import is_ready
    return {"en": is_ready("en"), "ja": is_ready("ja")}


@app.post("/asr")
async def post_asr(
    file: UploadFile = File(...),
    language: str = Form("ja"),
):
    """
    Transcribe speech to text.
    language: "en" (LFM2.5-Audio-1.5B) or "ja" (LFM2.5-Audio-1.5B-JP, default).
    Accepts a WAV file (16-bit PCM, mono, any sample rate).
    Returns {"text": "<transcription>"}.
    """
    import soundfile as sf
    from audio import transcribe

    raw = await file.read()
    buf = io.BytesIO(raw)
    data, sr = sf.read(buf, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)  # downmix to mono

    text = transcribe(data.tobytes(), sr, language=language)
    return {"text": text}


class TTSRequest(BaseModel):
    text: str
    language: str = "ja"


@app.post("/tts")
def post_tts(req: TTSRequest):
    """
    Synthesize speech from text.
    language: "en" (LFM2.5-Audio-1.5B) or "ja" (LFM2.5-Audio-1.5B-JP, default).
    Returns a WAV file (24 kHz, mono, 16-bit PCM).
    """
    from audio import synthesize
    wav_bytes = synthesize(req.text, language=req.language)
    return Response(content=wav_bytes, media_type="audio/wav")


@app.post("/voice/chat")
async def voice_chat(file: UploadFile = File(...)):  # noqa: B008
    """
    End-to-end voice chat using LFM2.5-Audio-1.5B (English).
    Accepts a WAV file, runs generate_interleaved, and returns:
      - WAV audio response (24 kHz PCM-16) as the body
      - X-Transcript header with the text portion of the reply
    """
    import urllib.parse
    import torch
    import soundfile as sf
    from liquid_audio import ChatState
    from audio import _load, _models, _processors

    _load("en")

    raw = await file.read()
    data, sr = sf.read(io.BytesIO(raw), dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)

    wav = torch.from_numpy(data).unsqueeze(0)
    proc  = _processors["en"]
    model = _models["en"]

    chat = ChatState(proc)
    chat.new_turn("system")
    chat.add_text("Respond with interleaved text and audio.")
    chat.end_turn()
    chat.new_turn("user")
    chat.add_audio(wav, int(sr))
    chat.end_turn()
    chat.new_turn("assistant")

    text_tokens: list = []
    audio_tokens: list = []
    with torch.no_grad():
        for t in model.generate_interleaved(
            **chat, max_new_tokens=512, audio_temperature=1.0, audio_top_k=4
        ):
            if t.numel() == 1:
                text_tokens.append(t)
            else:
                audio_tokens.append(t)

    transcript = "".join(proc.text.decode(t) for t in text_tokens)
    for tok in ("<|text_end|>", "<|audio_end|>", "<|end|>"):
        transcript = transcript.replace(tok, "")
    transcript = transcript.strip()

    expose = {"X-Transcript": urllib.parse.quote(transcript, safe=" ,.'!?"), "Access-Control-Expose-Headers": "X-Transcript"}

    if len(audio_tokens) > 1:
        codes    = torch.stack(audio_tokens[:-1], 1).unsqueeze(0)
        waveform = proc.decode(codes)
        buf = io.BytesIO()
        sf.write(buf, waveform.cpu().numpy()[0], 24_000, format="WAV", subtype="PCM_16")
        buf.seek(0)
        return Response(content=buf.read(), media_type="audio/wav", headers=expose)

    return Response(status_code=204, headers=expose)
