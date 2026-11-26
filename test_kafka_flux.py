"""Tests sans Kafka : logique de derive et journal d'audit."""
import random

import drift_consumer
from audit import audit_setpoint
from drift_consumer import SurveillanceDerive


def _alimenter(surveillance, positions):
    alertes = []
    for i, x in enumerate(positions):
        a = surveillance.ajouter({"bpm": "BPM-01", "seq": i, "position_mm": x})
        if a:
            alertes.append(a)
    return alertes


def test_flux_stable_pas_de_derive():
    random.seed(0)
    positions = [random.gauss(0, 0.05) for _ in range(400)]
    alertes = _alimenter(SurveillanceDerive(), positions)
    assert alertes and not any(a["drift_detected"] for a in alertes)


def test_derive_detectee():
    random.seed(1)
    ref = drift_consumer.TAILLE_REFERENCE
    positions = [random.gauss(0, 0.05) for _ in range(ref)]
    positions += [0.5 + random.gauss(0, 0.05) for _ in range(200)]
    alertes = _alimenter(SurveillanceDerive(), positions)
    assert alertes[-1]["drift_detected"]


class FauxProducteur:
    def __init__(self):
        self.envoyes = []

    def send(self, topic, value):
        self.envoyes.append((topic, value))

    def flush(self, timeout=None):
        pass


class ProducteurEnPanne(FauxProducteur):
    def send(self, topic, value):
        raise RuntimeError("Kafka indisponible")


def test_audit_publie_la_decision():
    p = FauxProducteur()
    assert audit_setpoint(75.0, {"status": "REJECTED"}, producer=p)
    topic, event = p.envoyes[0]
    assert topic == "setpoint-audit"
    assert event["status"] == "REJECTED" and event["consigne_demandee_A"] == 75.0


def test_audit_ne_bloque_pas_si_kafka_en_panne():
    assert audit_setpoint(44.0, {"status": "ACCEPTED"}, producer=ProducteurEnPanne()) is False
