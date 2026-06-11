import os
import requests

_LINE_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")


def send_line_alert(
    group_id,
    message_text,
):
    """
    Send a LINE message to a group.

    Parameters
    ----------
    group_id : str
        LINE group ID.

    message_text : str
        Message to send.

    Returns
    -------
    dict
        {
            "status": "SUCCESS" | "FAIL",
            "response_status": int,
            "response_text": str
        }
    """

    access_token = _LINE_TOKEN
    if not access_token:
        return {"status": "SKIPPED", "response_text": "LINE_CHANNEL_ACCESS_TOKEN not set"}

    url = "https://api.line.me/v2/bot/message/push"



    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "to": group_id,
        "messages": [
            {
                "type": "text",
                "text": message_text
            }
        ]
    }

    try:

        response = requests.post(
            url,
            headers=headers,
            json=payload
        )

        if response.status_code == 200:
            return {
                "status": "SUCCESS",
                "response_text": "SUCCESS"
            }

        return {
            "status": "FAIL",
            "response_text": response.text
        }

    except Exception as e:

        return {
            "status": "FAIL",
            "response_text": str(e)
        }