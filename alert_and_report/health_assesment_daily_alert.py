import json
import os

from chat_model import generate_lfm_response
from send_line_alert import send_line_alert

_LINE_GROUP_ID = os.environ.get("LINE_GROUP_ID", "")



def assess_health_risk(health_data, user_name="the user"):
    """
    Evaluate elderly check-in data and return
    health score, guardian flag and guardian message.

    Parameters
    ----------
    health_data : dict
        {
            "sleep_quality": "...",
            "physical_state": "...",
            "ate_meals": "...",
            "had_walk": "...",
            "concern_flagged": "..."
        }
    user_name : str
        Name of the elderly user as entered in their profile.

    Returns
    -------
    dict
        {
            "health_score": float,
            "guardian_contact_needed": bool,
            "guardian_message": str
        }
    """

    HEALTH_RISK_SYSTEM_PROMPT = f"""
    You are Anshin Care's health check-in evaluator.

    Your task is to evaluate {user_name}'s condition and return JSON only.

    Score Guidelines:
    - 1.0 = Excellent condition
    - 0.8 = Minor discomfort but generally well
    - 0.6 = Mild concern that should be monitored
    - 0.5 = Moderate concern
    - Below 0.5 = High concern requiring guardian notification
    - Below 0.3 = Urgent concern


    Evaluation Rules:
    - physical_state is the most important factor and should carry the most weightage.
    - Consider sleep_quality to some extent.
    - Consider ate_meals.
    - Consider had_walk to some extent.
    - Consider concern_flagged very high weightage only if it indicates a health problem, fall, injury, safety, emotional, or medical concern. otherwise it should not carry enough weightage.
    - Give less importance to non-health concerns such as shopping, chores, weather, or errands.
    - Use all information to determine a reasonable health_score.

    Guardian Contact Rules and Scoring Rules:
    - If health_score <= 0.5, set guardian_contact_needed to true and {user_name} is generally fine.
    - If health_score > 0.5, set guardian_contact_needed to false and {user_name} may need attention.

    Guardian Message Rules:
    - Always write the guardian_message message to {user_name}'s guardian very strictly and should always start with This is from Anshin Care., message should not address {user_name} directly it should tell condition of {user_name} instead.
    - Never address {user_name} directly.
    - If health_score > 0.5, summarize strictly {user_name}'s current condition is fine and mention any areas for improvement.
    - If health_score <= 0.5, summarize strictly {user_name}'s condition and recommend that the guardian check on or contact {user_name}.
    - Keep the guardian_message message natural and summarize the overall present condition and message always starts with This is Anshin Care.

    Return JSON only in this format:

    {{
    "health_score": 0.0,
    "guardian_contact_needed": false,
    "guardian_message": "This is Anshin Care"
    }}
    """
    health_data_llm= dict(list(health_data.items())[1:])

    response = generate_lfm_response(
        user_message=json.dumps(health_data_llm, indent=2),
        system_prompt=HEALTH_RISK_SYSTEM_PROMPT
    )

    response = response.strip()
    result = json.loads(response[response.find("{"):response.rfind("}") + 1])

    if result["health_score"] <= 0.5:
        result_line = send_line_alert(_LINE_GROUP_ID, result["guardian_message"])
        status = result_line["status"]
        response_text = result_line["response_text"]
    else:
        status = "None"
        response_text = "None"
    return result, status, response_text