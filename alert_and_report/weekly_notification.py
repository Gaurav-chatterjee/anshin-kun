import os
import sqlite3
import json
import pandas as pd
from chat_model import generate_lfm_response
from send_line_alert import send_line_alert

_LINE_GROUP_ID = os.environ.get("LINE_GROUP_ID", "")


def summarize_last_7_days_condition(db_path, user_name="the user"):
    """
    Query last 7 days of check-in history and create a plain text summary.
    """

    conn = sqlite3.connect(db_path)

    df = pd.read_sql_query("""
        SELECT
            date,
            routine,
            sleep_quality,
            physical_state,
            medicine_taken,
            ate_meals,
            mood,
            social_contact,
            concern_flagged,
            raw_transcript,
            created_at
        FROM daily_checkin
        WHERE date BETWEEN
            (
                SELECT date(MAX(date), '-6 day')
                FROM daily_checkin
            )
            AND
            (
                SELECT MAX(date)
                FROM daily_checkin
            )
        ORDER BY date, routine;
    """, conn)

    conn.close()

    if df.empty:
        return "No check-in records found for the last 7 days."

    parsed_records = []

    for _, row in df.iterrows():
        parsed_records.append({
            "date": row["date"],
            "routine": row["routine"],

            # Morning fields
            "sleep_quality": row.get("sleep_quality"),
            "physical_state": row.get("physical_state"),
            "had_walk": None,

            # Night fields
            "mood": row.get("mood"),
            "medicine_taken": row.get("medicine_taken"),
            "social_contact": row.get("social_contact"),

            # Common fields
            "ate_meals": row.get("ate_meals"),
            "concern_flagged": row.get("concern_flagged"),
            "raw_text": row.get("raw_transcript")
        })

    parsed_df = pd.DataFrame(parsed_records)

    report = ""
    report += f"{user_name} Last 7 Days Check-in Summary\n"
    report += "====================================\n\n"

    report += f"Period: {parsed_df['date'].min()} to {parsed_df['date'].max()}\n"
    report += f"Total check-ins: {len(parsed_df)}\n"
    report += f"Morning check-ins: {(parsed_df['routine'] == 'morning').sum()}\n"
    report += f"Night check-ins: {(parsed_df['routine'] == 'night').sum()}\n\n"

    # Morning summary
    morning_df = parsed_df[parsed_df["routine"] == "morning"]

    report += "Morning Condition Summary:\n"

    if not morning_df.empty:
        report += f"- Good/normal physical state records: {morning_df['physical_state'].isin(['good', 'normal']).sum()}\n"
        report += f"- Okay/fair physical state records: {morning_df['physical_state'].isin(['okay', 'fair']).sum()}\n"
        report += f"- Not well/bad physical state records: {morning_df['physical_state'].isin(['not well', 'bad']).sum()}\n"
        report += f"- Breakfast taken records: {(morning_df['ate_meals'] == 'yes').sum()}\n"
        report += f"- Breakfast partial/not yet records: {morning_df['ate_meals'].isin(['partial', 'not yet', 'partially']).sum()}\n"
        report += f"- Breakfast missed records: {(morning_df['ate_meals'] == 'no').sum()}\n"
        report += f"- Walk completed records: {(morning_df['had_walk'] == 'yes').sum()}\n"
        report += f"- No walk records: {(morning_df['had_walk'] == 'no').sum()}\n"
    else:
        report += "- No morning check-ins found.\n"

    report += "\n"

    # Night summary
    night_df = parsed_df[parsed_df["routine"] == "night"]

    report += "Night Condition Summary:\n"

    if not night_df.empty:
        report += f"- Good mood records: {(night_df['mood'] == 'good').sum()}\n"
        report += f"- Okay mood records: {(night_df['mood'] == 'okay').sum()}\n"
        report += f"- Difficult mood records: {(night_df['mood'] == 'difficult').sum()}\n"
        report += f"- Meals taken records: {(night_df['ate_meals'] == 'yes').sum()}\n"
        report += f"- Meals partial records: {night_df['ate_meals'].isin(['partial', 'partially']).sum()}\n"
        report += f"- Meals missed records: {(night_df['ate_meals'] == 'no').sum()}\n"
        report += f"- Medicine taken records: {(night_df['medicine_taken'] == 'yes').sum()}\n"
        report += f"- Medicine not sure records: {(night_df['medicine_taken'] == 'not sure').sum()}\n"
        report += f"- Medicine missed records: {(night_df['medicine_taken'] == 'no').sum()}\n"
        report += f"- Social contact records: {night_df['social_contact'].isin(['yes', 'a little']).sum()}\n"
        report += f"- No social contact records: {(night_df['social_contact'] == 'no').sum()}\n"
    else:
        report += "- No night check-ins found.\n"

    report += "\n"

    # Concerns
    report += "Concerns Reported:\n"

    concerns = parsed_df[
        parsed_df["concern_flagged"].notna()
        & (parsed_df["concern_flagged"].str.strip() != "")
        & (~parsed_df["concern_flagged"].str.lower().isin([
            "all good today",
            "everything is fine"
        ]))
    ]

    if concerns.empty:
        report += "- No specific concerns reported.\n"
    else:
        for _, row in concerns.iterrows():
            report += f"- {row['date']} ({row['routine']}): {row['concern_flagged']}\n"

    report += "\n"

    # Daily details
    report += "Daily Details:\n"

    for current_date in parsed_df["date"].unique():
        day_df = parsed_df[parsed_df["date"] == current_date]

        report += f"\n{current_date}\n"

        for _, row in day_df.iterrows():
            if row["routine"] == "morning":
                report += (
                    f"- Morning: "
                    f"Sleep={row['sleep_quality']}, "
                    f"Physical={row['physical_state']}, "
                    f"Breakfast={row['ate_meals']}, "
                    f"Walk={row['had_walk']}, "
                    f"Concern={row['concern_flagged']}\n"
                )

            elif row["routine"] == "night":
                report += (
                    f"- Night: "
                    f"Mood={row['mood']}, "
                    f"Meals={row['ate_meals']}, "
                    f"Medicine={row['medicine_taken']}, "
                    f"Social Contact={row['social_contact']}, "
                    f"Concern={row['concern_flagged']}\n"
                )

    WEEKLY_SUMMARY_SYSTEM_PROMPT = f"""
    You are Anshin Care, an elderly-care assistant.

    Your task is to write a weekly health and wellness summary for {user_name}'s guardian.
    The report should not exceed 1000 characters strictly.

    Input:
    - You will receive a detailed 7-day check-in report.
    - The report contains morning and night check-ins, meals, sleep, activity, medicine status, social contact, and concerns.

    Output rules:
    - Write the message to {user_name}'s guardian.
    - Always start with: "This is Anshin Care." but in whole summary this sentence should not have duplicate very strictly, this should be only once in starting strictly.
    - Do not address {user_name} directly.
    - Mention {user_name} by name.
    - Summarize the overall condition for the week.
    - Mention positive points.
    - Mention important concerns or repeated patterns.
    - Mention whether guardian follow-up is recommended.
    - Keep the tone calm, respectful, and family-friendly.
    - Keep the summary short enough to send on LINE.
    - Do not provide medical diagnosis.
    - Do not output JSON.
    - Output only the guardian message.

    Message structure:
    1. Overall weekly condition
    2. Positive points
    3. Concerns to monitor
    4. Suggested guardian action
    """


    response = generate_lfm_response(report, WEEKLY_SUMMARY_SYSTEM_PROMPT)
    result_line = send_line_alert(_LINE_GROUP_ID, response)
    status = result_line["status"]
    response_text = result_line["response_text"]

    return response, status, response_text