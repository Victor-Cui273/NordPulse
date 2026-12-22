"""Quix runs this callback before advancing the input offsets."""
import os
import re
import socket
from datetime import datetime
from uuid import UUID

import psycopg
from quixstreams import Application

WORKER = socket.gethostname()
INSERT = """INSERT INTO readings
(event_id,device,recorded,temp,humidity,voltage,alert,worker)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING"""

def classify(event):
    key = UUID(event["event_id"])
    device = event["device"]
    ts = datetime.fromisoformat(event["recorded"])
    temp, rh, volts = (float(event[k]) for k in ("temp","humidity","voltage"))
    if not (re.fullmatch(r"NP-\d{2}", device) and ts.tzinfo and
            -50 <= temp <= 100 and 0 <= rh <= 100 and 0 <= volts <= 10):
        raise ValueError("Invalid sensor reading")
    reasons = []
    if temp > 30:
        reasons.append("Перегрев")
    if rh > 75:
        reasons.append("Высокая влажность")
    if volts < 3:
        reasons.append("Низкое напряжение")
    return key, device, ts, temp, rh, volts, ", ".join(reasons), WORKER

def main():
    app = Application(broker_address=os.environ["BROKERS"],
                      consumer_group="nord-workers", auto_offset_reset="earliest",
                      auto_create_topics=False, commit_interval=2)
    source = app.topic("telemetry", value_deserializer="json")
    with psycopg.connect(os.environ["DB"], autocommit=True) as db:
        def persist(event):
            try:
                row = classify(event)
            except (ValueError, KeyError, TypeError) as exc:
                print("Rejected:", exc)
                return
            # Let DB errors stop the application. Replay is safe by event_id.
            db.execute(INSERT, row)
        app.dataframe(source).update(persist)
        app.run()

if __name__ == "__main__":
    main()