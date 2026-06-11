"""
On-device audio module using LiquidAI LFM2.5-Audio models.

Supports:
  "en"  →  LiquidAI/LFM2.5-Audio-1.5B        (English)
  "ja"  →  LiquidAI/LFM2.5-Audio-1.5B-JP     (Japanese)

ASR:  audio bytes (float32 PCM) → text
TTS:  text → WAV bytes at 24 kHz
"""

import io
import os
import pathlib

import numpy as np
import torch

AUDIO_MODEL_PATH_EN = os.environ.get(
    "ANSHIN_AUDIO_MODEL_EN",
    str(pathlib.Path(__file__).parent.parent / "models" / "LFM2.5-Audio-1.5B"),
)
AUDIO_MODEL_PATH_JP = os.environ.get(
    "ANSHIN_AUDIO_MODEL_JP",
    str(pathlib.Path(__file__).parent.parent / "models" / "LFM2.5-Audio-1.5B-JP"),
)

_models: dict[str, object] = {}
_processors: dict[str, object] = {}

_LANG_LABEL = {"en": "english", "ja": "japanese"}


def _model_path(language: str) -> str:
    if language == "en":
        return AUDIO_MODEL_PATH_EN
    return AUDIO_MODEL_PATH_JP


def is_ready(language: str = "ja") -> bool:
    """True only when the model.safetensors weight file for the given language is present."""
    return (pathlib.Path(_model_path(language)) / "model.safetensors").exists()


def _load(language: str) -> None:
    if language in _models:
        return
    path = _model_path(language)
    if not is_ready(language):
        raise RuntimeError(
            f"model.safetensors not found at {path}. "
            "The download may still be in progress."
        )
    try:
        from liquid_audio import LFM2AudioModel, LFM2AudioProcessor
        print(f"[audio] Loading {language!r} model from {path} …")
        # Pass Path object, not str — liquid_audio only skips snapshot_download for Path args
        local = pathlib.Path(path)
        device = "cpu"
        _processors[language] = LFM2AudioProcessor.from_pretrained(local, device=device).eval()
        _models[language] = LFM2AudioModel.from_pretrained(local, device=device).eval()
        print(f"[audio] {language!r} model loaded on {device}.")
    except Exception as exc:
        raise RuntimeError(f"Failed to load liquid-audio model: {exc}") from exc


def transcribe(pcm_bytes: bytes, sample_rate: int = 16000, language: str = "ja") -> str:
    """
    ASR: raw float32 PCM bytes → transcription string.
    pcm_bytes must be little-endian float32, mono, at sample_rate Hz.
    language: "en" for English, "ja" for Japanese.
    """
    _load(language)
    from liquid_audio import ChatState

    wav = torch.from_numpy(
        np.frombuffer(pcm_bytes, dtype=np.float32).copy()
    ).unsqueeze(0)

    lang_label = _LANG_LABEL.get(language, language)
    proc = _processors[language]
    model = _models[language]

    chat = ChatState(proc)
    chat.new_turn("system")
    chat.add_text(f"Perform ASR in {lang_label}.")
    chat.end_turn()
    chat.new_turn("user")
    chat.add_audio(wav, sample_rate)
    chat.end_turn()
    chat.new_turn("assistant")

    text = ""
    with torch.no_grad():
        for t in model.generate_sequential(**chat, max_new_tokens=512):
            if t.numel() == 1:
                text += proc.text.decode(t)
    return text


def synthesize(text: str, language: str = "ja") -> bytes:
    """
    TTS: text → WAV bytes (PCM 16-bit, 24 kHz, mono).
    language: "en" for English, "ja" for Japanese.
    Returns the complete WAV file as bytes.
    """
    _load(language)
    import soundfile as sf
    from liquid_audio import ChatState

    lang_label = _LANG_LABEL.get(language, language)
    proc = _processors[language]
    model = _models[language]

    chat = ChatState(proc)
    chat.new_turn("system")
    chat.add_text(f"Perform TTS in {lang_label}.")
    chat.end_turn()
    chat.new_turn("user")
    chat.add_text(text)
    chat.end_turn()
    chat.new_turn("assistant")

    audio_out: list[torch.Tensor] = []
    with torch.no_grad():
        for t in model.generate_sequential(
            **chat, max_new_tokens=512, audio_temperature=0.8, audio_top_k=64
        ):
            if t.numel() > 1:
                audio_out.append(t)

    if not audio_out:
        raise RuntimeError("Model produced no audio tokens.")

    audio_codes = torch.stack(audio_out[:-1], 1).unsqueeze(0)
    waveform = proc.decode(audio_codes)

    buf = io.BytesIO()
    sf.write(buf, waveform.cpu().numpy()[0], 24_000, format="WAV", subtype="PCM_16")
    buf.seek(0)
    return buf.read()
