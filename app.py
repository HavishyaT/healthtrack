"""HealthTrack: symptom logging API (Flask + SQLite) with a small static front-end."""
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import Flask, g, jsonify, request

PID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_DESC = 500

SCHEMA = """
CREATE TABLE IF NOT EXISTS symptom_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL,
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 10),
    timestamp TEXT NOT NULL,
    UNIQUE (patient_id, timestamp)
);
CREATE INDEX IF NOT EXISTS idx_logs_patient_ts ON symptom_logs (patient_id, timestamp);
"""


def now_iso(offset_us=0):
    t = datetime.now(timezone.utc) + timedelta(microseconds=offset_us)
    return t.isoformat(timespec="microseconds")


def validate_entry(data):
    """Return (clean_dict, None) or (None, (message, field))."""
    if not isinstance(data, dict):
        return None, ("Request body must be a JSON object.", None)
    desc = data.get("description")
    if not isinstance(desc, str) or not desc.strip():
        return None, ("Symptom description is required and cannot be empty.", "description")
    desc = desc.strip()
    if len(desc) > MAX_DESC:
        return None, (f"Description must be {MAX_DESC} characters or fewer.", "description")
    sev = data.get("severity")
    # bool is a subclass of int in Python, so reject it explicitly
    if isinstance(sev, bool) or not isinstance(sev, int):
        return None, ("Severity must be a whole number from 1 to 10.", "severity")
    if not 1 <= sev <= 10:
        return None, ("Severity must be between 1 and 10.", "severity")
    return {"description": desc, "severity": sev}, None


def create_app(db_path=None):
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config["DB_PATH"] = db_path or os.environ.get("HEALTHTRACK_DB", "healthtrack.db")
    with sqlite3.connect(app.config["DB_PATH"]) as c:
        c.executescript(SCHEMA)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_):
        conn = g.pop("db", None)
        if conn:
            conn.close()

    def err(msg, status=400, field=None):
        return jsonify({"error": msg, "field": field}), status

    def check_pid(pid):
        return bool(PID_RE.match(pid))

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.post("/api/patients/<pid>/symptoms")
    def add_symptom(pid):
        if not check_pid(pid):
            return err("Patient ID must be 1-64 letters, digits, '-' or '_'.", 400, "patient_id")
        clean, problem = validate_entry(request.get_json(silent=True))
        if problem:
            return err(problem[0], 400, problem[1])
        conn = db()
        for attempt in range(5):  # retry on the (unlikely) timestamp collision
            ts = now_iso(attempt)
            try:
                cur = conn.execute(
                    "INSERT INTO symptom_logs (patient_id, description, severity, timestamp) VALUES (?,?,?,?)",
                    (pid, clean["description"], clean["severity"], ts),
                )
                conn.commit()
                break
            except sqlite3.IntegrityError:
                conn.rollback()
        else:
            return err("Could not save entry, please retry.", 500)
        log = {"id": cur.lastrowid, "patient_id": pid, **clean, "timestamp": ts}
        return jsonify({"message": "Symptom logged successfully.", "log": log}), 201

    @app.get("/api/patients/<pid>/symptoms")
    def list_symptoms(pid):
        if not check_pid(pid):
            return err("Invalid patient ID.", 400, "patient_id")
        rows = db().execute(
            "SELECT id, patient_id, description, severity, timestamp FROM symptom_logs "
            "WHERE patient_id = ? ORDER BY timestamp ASC, id ASC",
            (pid,),
        ).fetchall()
        return jsonify({"patient_id": pid, "count": len(rows), "logs": [dict(r) for r in rows]})

    @app.get("/api/patients/<pid>/trend")
    def trend(pid):
        """Average severity per day for the last 30 days (days with no logs are omitted)."""
        if not check_pid(pid):
            return err("Invalid patient ID.", 400, "patient_id")
        cutoff = (datetime.now(timezone.utc) - timedelta(days=29)).strftime("%Y-%m-%d")
        rows = db().execute(
            "SELECT substr(timestamp,1,10) AS day, ROUND(AVG(severity),2) AS average, COUNT(*) AS count "
            "FROM symptom_logs WHERE patient_id = ? AND substr(timestamp,1,10) >= ? "
            "GROUP BY day ORDER BY day",
            (pid, cutoff),
        ).fetchall()
        return jsonify({"patient_id": pid, "days": 30, "points": [dict(r) for r in rows]})

    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5000)
