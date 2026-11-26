"""Consommateur Kafka : surveillance de derive en continu.

Lit les mesures du topic beam-measurements, construit une distribution
de reference avec les premieres mesures, puis compare regulierement la
fenetre la plus recente a cette reference (test de Kolmogorov-Smirnov,
fonction detect_feature_drift de drift_monitoring.py).
Chaque resultat est publie dans le topic drift-alerts.
"""
import json
import os
from collections import deque

import numpy as np
from kafka import KafkaConsumer, KafkaProducer

from drift_monitoring import detect_feature_drift

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")
TOPIC_IN = os.getenv("TOPIC_MEASUREMENTS", "beam-measurements")
TOPIC_OUT = os.getenv("TOPIC_ALERTS", "drift-alerts")
TAILLE_REFERENCE = int(os.getenv("TAILLE_REFERENCE", "100"))
TAILLE_FENETRE = int(os.getenv("TAILLE_FENETRE", "60"))
VERIFIER_TOUTES_LES = int(os.getenv("VERIFIER_TOUTES_LES", "30"))


class SurveillanceDerive:
    """Logique metier, separee de Kafka pour pouvoir la tester."""

    def __init__(self):
        self.reference = []
        self.fenetre = deque(maxlen=TAILLE_FENETRE)
        self.compteur = 0

    def ajouter(self, mesure: dict):
        """Ajoute une mesure ; renvoie une alerte quand une verification a lieu."""
        x = mesure["position_mm"]
        if len(self.reference) < TAILLE_REFERENCE:
            self.reference.append(x)
            return None
        self.fenetre.append(x)
        self.compteur += 1
        if len(self.fenetre) < TAILLE_FENETRE or self.compteur % VERIFIER_TOUTES_LES:
            return None
        res = detect_feature_drift(np.array(self.reference), np.array(self.fenetre))
        res.update({
            "bpm": mesure["bpm"],
            "seq": mesure["seq"],
            "moyenne_fenetre_mm": round(float(np.mean(self.fenetre)), 4),
            "moyenne_reference_mm": round(float(np.mean(self.reference)), 4),
        })
        return res


def main() -> None:
    consumer = KafkaConsumer(
        TOPIC_IN,
        bootstrap_servers=BOOTSTRAP,
        group_id="drift-monitoring",
        auto_offset_reset="earliest",
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
    )
    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    surveillance = SurveillanceDerive()
    print(f"Consommateur connecte a {BOOTSTRAP} : {TOPIC_IN} -> {TOPIC_OUT}")
    for message in consumer:
        alerte = surveillance.ajouter(message.value)
        if alerte:
            producer.send(TOPIC_OUT, alerte)
            print(f"seq {alerte['seq']} : {alerte['status']} (p={alerte['p_value']})")


if __name__ == "__main__":
    main()
