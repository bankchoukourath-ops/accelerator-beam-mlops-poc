"""Journal d'audit des consignes : chaque decision est publiee dans Kafka.

Best effort : si Kafka est indisponible, la consigne n'est pas bloquee
(la securite est assuree par Redis et les bornes), mais l'echec est trace.
"""
import json
import os
from datetime import datetime, timezone

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")
TOPIC_AUDIT = os.getenv("TOPIC_AUDIT", "setpoint-audit")

_producer = None


def _get_producer():
    global _producer
    if _producer is None:
        from kafka import KafkaProducer
        _producer = KafkaProducer(
            bootstrap_servers=BOOTSTRAP,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
    return _producer


def audit_setpoint(target_current: float, result: dict, producer=None) -> bool:
    """Publie la consigne demandee et la decision prise. Renvoie True si envoye."""
    event = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "outil": "apply_magnet_correction",
        "consigne_demandee_A": target_current,
        **result,
    }
    try:
        p = producer or _get_producer()
        p.send(TOPIC_AUDIT, event)
        p.flush(timeout=5)
        return True
    except Exception as exc:  # Kafka indisponible : on trace sans bloquer
        print(f"[audit] echec d'envoi vers Kafka : {exc}")
        return False
