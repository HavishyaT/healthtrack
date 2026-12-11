"""Fill the DB with 30 days of demo data: python seed.py [patient-id]"""
import random
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

from app import SCHEMA

pid = sys.argv[1] if len(sys.argv) > 1 else "patient-1"
symptoms = ["Headache", "Fatigue", "Nausea", "Joint pain", "Dizziness"]
conn = sqlite3.connect("healthtrack.db")
conn.executescript(SCHEMA)
now = datetime.now(timezone.utc)
for d in range(29, -1, -1):
    for i in range(random.randint(1, 2)):
        ts = (now - timedelta(days=d, minutes=i * 7)).isoformat(timespec="microseconds")
        conn.execute("INSERT OR IGNORE INTO symptom_logs (patient_id, description, severity, timestamp) VALUES (?,?,?,?)",
                     (pid, random.choice(symptoms), random.randint(2, 9), ts))
conn.commit()
print("Seeded", pid)
