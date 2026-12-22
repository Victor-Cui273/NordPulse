"""A simulated fleet. Kafka keys keep each device's records together."""
import json
import math
import os
import random
import time
import uuid
from datetime import datetime, timezone

import psycopg
from confluent_kafka import Producer

def delivered(error, msg):
    if error:
        raise RuntimeError(str(error))

def main():
    kafka = Producer({"bootstrap.servers": os.environ["BROKERS"],
                      "enable.idempotence": True, "linger.ms": 15})
    with psycopg.connect(os.environ["DB"], autocommit=True) as db:
        cleanup_at = 0
        while True:
            start = time.monotonic()
            hot, rate = db.execute(
                "SELECT hot_until > now(),rate FROM controls WHERE id=1"
            ).fetchone()
            if start >= cleanup_at:
                db.execute("DELETE FROM readings WHERE recorded < now()-interval '2 hours'")
                cleanup_at = start + 300
            for n in range(rate):
                for i in range(1, 13):
                    t = time.time()
                    device = f"NP-{i:02d}"
                    event = dict(
                        event_id=str(uuid.uuid4()), device=device,
                        recorded=datetime.now(timezone.utc).isoformat(),
                        temp=round(21 + i*.28 + 1.6*math.sin(t/12+i)
                                   + random.uniform(-.3,.3) + (14 if hot and i==1 else 0), 1),
                        humidity=round(49+6*math.cos(t/20+i)+random.uniform(-1,1),1),
                        voltage=round(random.uniform(3.18,3.42),2))
                    kafka.produce("telemetry", key=device, value=json.dumps(event),
                                  on_delivery=delivered)
                kafka.poll(0)
                time.sleep(max(0, start+(n+1)/rate-time.monotonic()))

if __name__ == "__main__":
    main()