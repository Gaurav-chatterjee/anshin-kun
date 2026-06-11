import sqlite3
import json
from datetime import date, datetime

DB_PATH = "anshin.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS triage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            checkin_type TEXT,
            user_message TEXT,
            risk_level TEXT,
            risk_score REAL,
            ai_initiation TEXT,
            family_alert_msg TEXT,
            line_flag TEXT,
            line_msg_send_status INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS medicine_schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_name TEXT,
            medicine_name_jp TEXT,
            scheduled_time TEXT,
            instruction TEXT
        );
        CREATE TABLE IF NOT EXISTS family_contact (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            relationship TEXT,
            line_group_id TEXT,
            alert_pending TEXT,
            last_alerted TEXT
        );
        CREATE TABLE IF NOT EXISTS daily_checkin_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            checkin_type TEXT,
            question_order INTEGER,
            question_en TEXT,
            active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS cron_jobs (
            cron_job_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_name TEXT,
            job_type TEXT,
            job_context TEXT,
            cron_expression TEXT,
            priority INTEGER DEFAULT 0,
            retry_flag INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS cron_job_execute_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cron_job_id INTEGER,
            job_name TEXT,
            job_type TEXT,
            scheduled_time DATETIME,
            status TEXT,
            started_at DATETIME,
            finished_at DATETIME,
            message TEXT
        );
        CREATE TABLE IF NOT EXISTS user_profile (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            age INTEGER,
            conditions TEXT,
            morning_time TEXT DEFAULT '08:00',
            evening_time TEXT DEFAULT '20:00',
            language TEXT DEFAULT 'ja',
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS daily_checkin (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            routine TEXT NOT NULL,
            sleep_quality TEXT,
            physical_state TEXT,
            medicine_taken TEXT,
            ate_meals TEXT,
            mood TEXT,
            social_contact TEXT,
            concern_flagged TEXT,
            raw_transcript TEXT,
            risk_score REAL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    # Migrate existing databases that predate the risk_score column
    try:
        conn.execute("ALTER TABLE daily_checkin ADD COLUMN risk_score REAL")
        conn.commit()
    except Exception:
        pass  # column already exists
    conn.close()


def log_triage(data: dict):
    conn = get_conn()
    conn.execute(
        """INSERT INTO triage_logs
           (timestamp, checkin_type, user_message, risk_level, risk_score, family_alert_msg)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            data.get("timestamp", datetime.utcnow().isoformat()),
            data.get("checkin_type"),
            data.get("input_text") or data.get("user_message"),
            data.get("severity") or data.get("risk_level"),
            data.get("risk_score"),
            data.get("family_alert") or data.get("family_alert_msg"),
        ),
    )
    conn.commit()
    conn.close()


def get_history(limit: int = 7):
    conn = get_conn()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM triage_logs ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()]
    conn.close()
    for r in rows:
        r.setdefault("input_text", r.get("user_message", ""))
        r.setdefault("severity", r.get("risk_level", "LOW"))
        r.setdefault("recommended_action", "")
    return rows


def get_medicines():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM medicine_schedule").fetchall()]
    conn.close()
    for r in rows:
        r.setdefault("name", r.get("medicine_name", ""))
        r.setdefault("dose", r.get("instruction", ""))
        r.setdefault("times", r.get("scheduled_time", ""))
    return rows


def add_medicine(name: str, name_jp: str, dose: str, times: list) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO medicine_schedule (medicine_name, medicine_name_jp, instruction, scheduled_time) VALUES (?, ?, ?, ?)",
        (name, name_jp or None, dose, json.dumps(times)),
    )
    mid = cur.lastrowid
    conn.commit()
    conn.close()
    return mid


def update_medicine(mid: int, name: str, name_jp: str, dose: str, times: list):
    conn = get_conn()
    conn.execute(
        "UPDATE medicine_schedule SET medicine_name=?, medicine_name_jp=?, instruction=?, scheduled_time=? WHERE id=?",
        (name, name_jp or None, dose, json.dumps(times), mid),
    )
    conn.commit()
    conn.close()


def delete_medicine(mid: int):
    conn = get_conn()
    conn.execute("DELETE FROM medicine_schedule WHERE id=?", (mid,))
    conn.commit()
    conn.close()


def get_checkin_today(today: str) -> dict:
    conn = get_conn()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM daily_checkin WHERE date=?", (today,)
    ).fetchall()]
    conn.close()
    result = {"morning": None, "night": None}
    for r in rows:
        result[r["routine"]] = r
    return result


def save_checkin(data: dict):
    conn = get_conn()
    conn.execute(
        """INSERT INTO daily_checkin
           (date, routine, sleep_quality, physical_state, medicine_taken,
            ate_meals, mood, social_contact, concern_flagged, raw_transcript, risk_score)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            data.get("date", date.today().isoformat()),
            data.get("routine"),
            data.get("sleep_quality"),
            data.get("physical_state"),
            data.get("medicine_taken"),
            data.get("ate_meals"),
            data.get("mood"),
            str(data.get("social_contact", "")) if data.get("social_contact") is not None else None,
            data.get("concern_flagged"),
            data.get("raw_transcript"),
            data.get("risk_score"),
        ),
    )
    conn.commit()
    conn.close()


def get_all_contacts():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM family_contact").fetchall()]
    conn.close()
    for r in rows:
        r.setdefault("phone", r.get("line_group_id", ""))
    return rows


def get_pending_alerts():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM family_contact WHERE alert_pending IS NOT NULL"
    ).fetchall()]
    conn.close()
    for r in rows:
        r.setdefault("phone", r.get("line_group_id", ""))
    return rows


def set_family_alerts(message: str):
    conn = get_conn()
    conn.execute("UPDATE family_contact SET alert_pending=?", (message,))
    conn.commit()
    conn.close()


def get_latency_stats() -> dict:
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM triage_logs").fetchone()[0]
    conn.close()
    return {"avg_ms": 0, "p95_ms": 0, "total_calls": count}


def get_last_7_days_checkins():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM daily_checkin ORDER BY date DESC LIMIT 14"
    ).fetchall()]
    conn.close()
    return rows


def get_profile() -> dict:
    conn = get_conn()
    row = conn.execute("SELECT * FROM user_profile ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    return dict(row) if row else {}


def save_profile(data: dict):
    conn = get_conn()
    existing = conn.execute("SELECT id FROM user_profile LIMIT 1").fetchone()
    if existing:
        conn.execute(
            """UPDATE user_profile
               SET name=?, age=?, conditions=?, morning_time=?, evening_time=?,
                   language=?, updated_at=CURRENT_TIMESTAMP
               WHERE id=?""",
            (
                data.get("name"), data.get("age"), data.get("conditions"),
                data.get("morning_time", "08:00"), data.get("evening_time", "20:00"),
                data.get("language", "ja"), existing[0],
            ),
        )
    else:
        conn.execute(
            """INSERT INTO user_profile (name, age, conditions, morning_time, evening_time, language)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                data.get("name"), data.get("age"), data.get("conditions"),
                data.get("morning_time", "08:00"), data.get("evening_time", "20:00"),
                data.get("language", "ja"),
            ),
        )
    conn.commit()
    conn.close()


def add_family_contact(name: str, relationship: str, phone: str = "") -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO family_contact (name, relationship, line_group_id) VALUES (?, ?, ?)",
        (name, relationship, phone),
    )
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return cid
