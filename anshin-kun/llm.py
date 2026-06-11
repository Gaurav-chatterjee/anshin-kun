import os
import json

BACKEND = os.environ.get("ANSHIN_BACKEND", "mock")
MODEL_ID = os.environ.get("ANSHIN_MODEL_ID", "LiquidAI/LFM2.5-1.2B-JP-202606")

_model = None
_tokenizer = None


def _load_hf():
    global _model, _tokenizer
    if _model is not None:
        return
    from transformers import AutoModelForCausalLM, AutoTokenizer
    import torch
    _tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    _model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID, torch_dtype=torch.float16, device_map="auto"
    )


def _mock_generate(messages: list) -> str:
    user_text = ""
    for m in reversed(messages):
        if m["role"] == "user":
            user_text = m["content"].lower()
            break

    HIGH_KW = [
        "fell", "fall", "bath", "chest", "dizzy", "めまい", "転倒", "胸",
        "立てない", "breathing", "blood", "unconscious", "tasukete", "たすけて",
    ]
    LOW_KW = ["kusuri", "medicine", "薬", "忘れた", "思い出せない"]

    severity = "MEDIUM"
    call_emergency = False
    family_alert = ""
    spoken_reply = "聞こえました。もう少し教えていただけますか？ / I hear you. Can you tell me a bit more?"
    follow_up = "どんな様子ですか？ / How are you feeling right now?"
    recommended_action = "ゆっくり休んでください。悪化したらまた呼んでください。/ Please rest. Call me if it gets worse."

    for kw in HIGH_KW:
        if kw in user_text:
            severity = "HIGH"
            call_emergency = True
            family_alert = "緊急事態が報告されました。至急ご確認ください。119番通報を推奨します。"
            spoken_reply = "すぐそばにいます。動かないでください。助けを呼びます。/ I am right here. Please stay still. Help is coming."
            follow_up = ""
            recommended_action = "119番に電話してください。横になって動かないでください。/ Call 119 immediately. Do not move."
            break

    if severity != "HIGH":
        for kw in LOW_KW:
            if kw in user_text:
                severity = "LOW"
                spoken_reply = "大丈夫ですよ。一緒に確認しましょう。あわてなくて平気です。"
                follow_up = "お薬の箱は近くにありますか？"
                recommended_action = "お薬の箱を確認して、今日の分が残っているかチェックしてください。"
                break

    return json.dumps({
        "severity": severity,
        "spoken_reply": spoken_reply,
        "follow_up_question": follow_up,
        "recommended_action": recommended_action,
        "call_emergency": call_emergency,
        "family_alert": family_alert,
    }, ensure_ascii=False)


def _hf_generate(messages: list) -> str:
    _load_hf()
    import torch
    prompt = _tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    inputs = _tokenizer(prompt, return_tensors="pt").to(_model.device)
    with torch.no_grad():
        output = _model.generate(
            **inputs,
            max_new_tokens=256,
            do_sample=False,
            repetition_penalty=1.1,
        )
    generated = output[0][inputs["input_ids"].shape[1]:]
    return _tokenizer.decode(generated, skip_special_tokens=True)


def generate(messages: list) -> str:
    if BACKEND == "hf":
        return _hf_generate(messages)
    return _mock_generate(messages)
