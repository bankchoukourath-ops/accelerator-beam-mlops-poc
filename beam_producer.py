"""Producteur Kafka : simule les mesures d'un BPM (Beam Position Monitor).

Chaque seconde, une mesure de position du faisceau est publiee en JSON
dans le topic beam-measurements. Une lente derive est ajoutee au bruit
pour que drift_monitoring ait quelque chose a detecter.
"""
import json
import os
import random
import time
from datetime import datetime, timezone

from kafka import KafkaProducer

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")
TOPIC = os.getenv("TOPIC_MEASUREMENTS", "beam-measurements")
PERIODE_S = float(os.getenv("PERIODE_S", "1"))
DERIVE_MM_PAR_MESURE = float(os.getenv("DERIVE_MM_PAR_MESURE", "0.002"))


def mesure(i: int) -> dict:
    """Position = derive lente + bruit gaussien."""
    position = DERIVE_MM_PAR_MESURE * i + random.gauss(0, 0.05)
    return {
        "bpm": "BPM-01",
        "seq": i,
        "position_mm": round(position, 4),
        "ts": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    print(f"Producteur connecte a {BOOTSTRAP}, topic {TOPIC}")
    i = 0
    while True:
        m = mesure(i)
        producer.send(TOPIC, m)
        if i % 10 == 0:
            print(f"envoye : {m}")
        i += 1
        time.sleep(PERIODE_S)


if __name__ == "__main__":
    main()
