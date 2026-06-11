import json
import os

from chat_model import generate_lfm_response
from send_line_alert import send_line_alert

_LINE_GROUP_ID = os.environ.get("LINE_GROUP_ID", "")



def emergency(emergency_str, user_name="the user"):
    """
    Evaluate elderly emergency string

    Parameters
    ----------
    emergency_str : str
    user_name : str
        Name of the elderly user as entered in their profile.

    """

    EMERGENCY_CHECK_SYSTEM_PROMPT = f"""
    You are Anshin Care emergency classifier.

    You must classify the message about {user_name}.

    Emergency keywords or meanings:
    fall, injury, chest pain, breathing issue, cannot breathe, dizzy, severe pain,
    bleeding, confusion, cannot stand, cannot walk, unsafe, urgent help.

    Important rule:
    guardian message should be towards guardian only about {user_name}'s current condition.
    If guardian_message asks the guardian to check, contact, visit, help, or assist {user_name},
    then emergency_detected must be true.

    Classification rules:
    - If the message has any health or safety concern, emergency_detected = true.
    - If the message mentions breathing issue, emergency_detected = true.
    - If unsure, emergency_detected = true.
    - Use false only for clearly normal/non-health messages.

    Message rules:
    - Always write to {user_name}'s guardian.
    - Never write to {user_name} directly.
    - If emergency_detected is true, guardian_message must start with "This is Anshin Care."
    - If emergency_detected is true, ask the guardian to check or contact {user_name} immediately.
    - If emergency_detected is false, guardian_message must be exactly "This is Anshin Care. No emergency."

    Return JSON only.

    Examples:

    Input: "I have a breathing issue since yesterday evening."
    Output:
    {{
    "emergency_detected": true,
    "guardian_message": "This is Anshin Care. {user_name} reported a breathing issue since yesterday evening. Please contact or check on {user_name} immediately."
    }}

    Input: "I need to buy vegetables."
    Output:
    {{
    "emergency_detected": false,
    "guardian_message": "This is Anshin Care. No emergency."
    }}

    Input: "I fell near the stairs."
    Output:
    {{
    "emergency_detected": true,
    "guardian_message": "This is Anshin Care. {user_name} reported a fall near the stairs. Please contact or check on {user_name} immediately."
    }}

    Now classify the user's input and return only this JSON format:

    {{
    "emergency_detected": true,
    "guardian_message": ""
    }}
    """
    response = generate_lfm_response(
        emergency_str,
        system_prompt=EMERGENCY_CHECK_SYSTEM_PROMPT
    )

    result = json.loads(response)

    if result["emergency_detected"] ==True:
        status, response_text = send_line_alert(_LINE_GROUP_ID, result["guardian_message"])
    else:
        status="None"
        response_text="None"
    return result,status,response_text