import json
import os

from chat_model import generate_lfm_response
from send_line_alert import send_line_alert

_LINE_GROUP_ID = os.environ.get("LINE_GROUP_ID", "")


def assess_log_risk(conversation, language="en", user_name="the user"):
    """
    Evaluate a logged user-AI conversation and return a risk score,
    guardian alert message, and first-aid speech for the user.

    Parameters
    ----------
    conversation : dict
        {
            "turn_1": {"user_msg": "...", "ai_response": "..."},
            "turn_2": {"user_msg": "...", "ai_response": "..."},
            ...
        }
    language : str
        "en" or "ja" — controls the language of first_aid_speech

    Returns
    -------
    tuple
        (result dict, line_status, line_response_text)
        result = {
            "risk_score": float,
            "alert_needed": bool,
            "alert_message": str,   -- to guardian via LINE
            "first_aid_speech": str -- spoken aloud to the user
        }
    """

    lang_instruction = (
        "Write first_aid_speech in Japanese." if language == "ja"
        else "Write first_aid_speech in English."
    )

    LOG_RISK_SYSTEM_PROMPT = f"""
    You are Anshin Care's conversation risk evaluator.

    Your task is to evaluate a logged conversation between {user_name} and the AI assistant,
    and return JSON only.

    Risk Score Guidelines:
    - 0.0 = Completely fine, no concern at all
    - 0.2 = Minor mention, nothing alarming
    - 0.4 = Mild concern, worth monitoring
    - 0.6 = Moderate concern, guardian should be aware
    - 0.8 = High concern, guardian should check on {user_name} soon
    - 1.0 = Urgent, immediate guardian contact needed

    Evaluation Rules:
    - Look for physical distress: pain, falls, injuries, dizziness, breathing problems
    - Look for emotional distress: sadness, loneliness, anxiety, hopelessness, fear
    - Look for safety concerns: being alone, unable to move, dangerous situations
    - Look for medical concerns: missed medication, worsening known conditions
    - Give high risk scores to: falls, chest pain, difficulty breathing, injury, cannot stand
    - Give moderate risk scores to: persistent pain, missed meals, extreme isolation, confusion
    - Give low risk scores to: general complaints about weather, minor errands, everyday topics

    Alert Rules:
    - If risk_score > 0.5, set alert_needed to true
    - If risk_score <= 0.5, set alert_needed to false

    Alert Message Rules (alert_message):
    - Always start with "This is Anshin Care."
    - Write to {user_name}'s guardian, never address {user_name} directly
    - If alert_needed is true, describe specifically what {user_name} said and why it is concerning,
      and tell the guardian to check on or contact {user_name}
    - If alert_needed is false, write one sentence saying {user_name} appears to be doing fine
    - Must be a complete, meaningful sentence — never just "This is Anshin Care."

    First Aid Speech Rules (first_aid_speech):
    - {lang_instruction}
    - Address {user_name} directly with immediate, practical instructions
    - If alert_needed is true, give 1-2 calm, clear first-aid steps relevant to what was reported
      (e.g. stay still, do not stand, breathe slowly, take medicine, drink water)
      and reassure them that help has been notified
    - If alert_needed is false, set first_aid_speech to an empty string ""
    - Keep it under 2 sentences

    Return JSON only in this format:

    {{
        "risk_score": 0.0,
        "alert_needed": false,
        "alert_message": "This is Anshin Care.",
        "first_aid_speech": ""
    }}
    """

    lines = []
    for turn in conversation.values():
        user_msg = turn.get("user_msg", "").strip()
        ai_response = turn.get("ai_response", "").strip()
        if user_msg:
            lines.append(f"User: {user_msg}")
        if ai_response:
            lines.append(f"AI: {ai_response}")

    conversation_text = "\n".join(lines)

    response = generate_lfm_response(
        user_message=conversation_text,
        system_prompt=LOG_RISK_SYSTEM_PROMPT,
        max_new_tokens=256
    )

    response = response.strip()
    result = json.loads(response[response.find("{"):response.rfind("}") + 1])

    if not result["alert_message"].startswith("This is Anshin Care"):
        result["alert_message"] = "This is Anshin Care. " + result["alert_message"]

    # Clear first-aid speech when no alert is needed
    if not result["alert_needed"]:
        result["first_aid_speech"] = ""

    if result["risk_score"] > 0.5:
        result_line = send_line_alert(_LINE_GROUP_ID, result["alert_message"])
        status = result_line["status"]
        response_text = result_line["response_text"]
    else:
        status = "None"
        response_text = "None"

    return result, status, response_text
