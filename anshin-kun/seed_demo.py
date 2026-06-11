"""Seeds 7 days of realistic demo data so the app feels lived-in."""
import json
import sqlite3
from datetime import date, timedelta
import database

MORNING = [
    dict(sleep_quality="good",      physical_state="normal",    medicine_taken="yes", ate_meals="yes",     mood="good",    social_contact=1, has_plans=1),
    dict(sleep_quality="poor",      physical_state="dizziness", medicine_taken="yes", ate_meals="partial",  mood="neutral", social_contact=0, has_plans=0),
    dict(sleep_quality="good",      physical_state="normal",    medicine_taken="yes", ate_meals="yes",     mood="good",    social_contact=1, has_plans=1),
    dict(sleep_quality="disturbed", physical_state="pain",      medicine_taken="no",  ate_meals="partial",  mood="low",     social_contact=0, has_plans=0, concern_flagged="腰の痛みを訴えていた"),
    dict(sleep_quality="good",      physical_state="normal",    medicine_taken="yes", ate_meals="yes",     mood="good",    social_contact=1, has_plans=1),
    dict(sleep_quality="good",      physical_state="normal",    medicine_taken="yes", ate_meals="yes",     mood="neutral", social_contact=0, has_plans=0),
    dict(sleep_quality="poor",      physical_state="normal",    medicine_taken="yes", ate_meals="yes",     mood="neutral", social_contact=1, has_plans=1),
]

NIGHT = [
    dict(ate_meals="yes",     medicine_taken="yes", social_contact=1, mood="good"),
    dict(ate_meals="partial",  medicine_taken="yes", social_contact=0, mood="low"),
    dict(ate_meals="yes",     medicine_taken="yes", social_contact=1, mood="good"),
    dict(ate_meals="no",      medicine_taken="no",  social_contact=0, mood="low",  concern_flagged="食事を取れなかった"),
    dict(ate_meals="yes",     medicine_taken="yes", social_contact=1, mood="good"),
    dict(ate_meals="yes",     medicine_taken="yes", social_contact=0, mood="neutral"),
    dict(ate_meals="yes",     medicine_taken="yes", social_contact=1, mood="good"),
]

TRIAGE_EVENTS = [
    dict(
        days_ago=5, time="10:15:00",
        input_text="今日は薬を飲んだか思い出せないの",
        severity="LOW",
        spoken_reply="大丈夫ですよ。一緒に確認しましょう。あわてなくて平気です。",
        recommended_action="お薬の箱を確認して、今日の分が残っているかチェックしてください。",
        call_emergency=0, family_alert="", latency_ms=145.2,
    ),
    dict(
        days_ago=3, time="14:30:00",
        input_text="少し疲れていて、体がだるいです",
        severity="MEDIUM",
        spoken_reply="お疲れのようですね。ゆっくり横になってください。",
        recommended_action="水を飲んで横になってください。悪化したらまた呼んでください。",
        call_emergency=0, family_alert="だるさを訴えています。ご確認をお願いします。", latency_ms=178.4,
    ),
    dict(
        days_ago=1, time="09:45:00",
        input_text="めまいがして、立てません",
        severity="HIGH",
        spoken_reply="すぐそばにいます。動かないでください。助けを呼びます。",
        recommended_action="119番に電話してください。横になって動かないでください。",
        call_emergency=1, family_alert="めまいで立てない状態です。至急ご確認ください。119番通報を推奨します。", latency_ms=210.8,
    ),
]


def seed():
    database.init_db()
    conn = sqlite3.connect(database.DB_PATH)
    c = conn.cursor()

    for tbl in ("daily_checkin", "triage_logs", "medicine_schedule", "family_contact"):
        c.execute(f"DELETE FROM {tbl}")

    today = date.today()

    for i, (m, n) in enumerate(zip(MORNING, NIGHT)):
        day = (today - timedelta(days=6 - i)).isoformat()
        c.execute(
            """INSERT INTO daily_checkin
               (date,routine,sleep_quality,physical_state,medicine_taken,
                ate_meals,mood,social_contact,concern_flagged,raw_transcript)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (day, "morning", m["sleep_quality"], m["physical_state"], m["medicine_taken"],
             m["ate_meals"], m["mood"], str(m["social_contact"]),
             m.get("concern_flagged"), "Morning check-in."),
        )
        c.execute(
            """INSERT INTO daily_checkin
               (date,routine,sleep_quality,physical_state,medicine_taken,
                ate_meals,mood,social_contact,concern_flagged,raw_transcript)
               VALUES (?,?,NULL,NULL,?,?,?,?,?,?)""",
            (day, "night", n["medicine_taken"], n["ate_meals"], n["mood"],
             str(n["social_contact"]), n.get("concern_flagged"), "Night check-in."),
        )

    for e in TRIAGE_EVENTS:
        ts = (today - timedelta(days=e["days_ago"])).isoformat() + "T" + e["time"]
        c.execute(
            """INSERT INTO triage_logs
               (timestamp,user_message,risk_level,ai_initiation,family_alert_msg)
               VALUES (?,?,?,?,?)""",
            (ts, e["input_text"], e["severity"], e["spoken_reply"], e["family_alert"]),
        )

    c.execute(
        "INSERT INTO medicine_schedule (medicine_name,instruction,scheduled_time) VALUES (?,?,?)",
        ("血圧の薬 / Blood pressure", "1錠", json.dumps(["08:00"])),
    )
    c.execute(
        "INSERT INTO medicine_schedule (medicine_name,instruction,scheduled_time) VALUES (?,?,?)",
        ("心臓の薬 / Heart medication", "1錠", json.dumps(["08:00", "21:00"])),
    )

    c.execute(
        """INSERT INTO family_contact (name,line_group_id,relationship,alert_pending,last_alerted)
           VALUES (?,?,?,?,?)""",
        (
            "田中さくら", "090-1234-5678", "娘 / Daughter",
            "めまいで立てない状態です。至急ご確認ください。119番通報を推奨します。",
            (today - timedelta(days=1)).isoformat() + "T09:45:00",
        ),
    )

    conn.commit()
    conn.close()
    print("Demo data seeded! / デモデータを挿入しました。")
    print(f"  7 morning + 7 night check-ins ({today - timedelta(days=6)} → {today})")
    print("  3 triage events (LOW / MEDIUM / HIGH)")
    print("  2 medicines, 1 family contact with pending alert")


if __name__ == "__main__":
    seed()
