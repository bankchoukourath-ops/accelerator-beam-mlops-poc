"""Limitation de debit des consignes envoyees par l'agent IA (Redis).

Fenetre glissante : au plus MAX_SETPOINTS_PER_WINDOW consignes par
WINDOW_SECONDS, partagee entre toutes les instances de la passerelle MCP.

Choix de securite : si Redis est injoignable, la consigne est REFUSEE
(fail-closed). Sur un systeme critique, mieux vaut bloquer l'agent que
le laisser agir sans garde-fou.
"""
import os
import time
import uuid

import redis

MAX_SETPOINTS_PER_WINDOW = int(os.getenv("MAX_SETPOINTS_PER_WINDOW", "5"))
WINDOW_SECONDS = int(os.getenv("WINDOW_SECONDS", "60"))
KEY = "mcp:setpoints:window"


def get_client() -> redis.Redis:
    """Connexion Redis a partir de REDIS_URL, ex. redis://:motdepasse@redis:6379/0"""
    return redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                                socket_timeout=2, socket_connect_timeout=2)


def allow_setpoint(client: redis.Redis, now: float | None = None) -> dict:
    """Enregistre une tentative et dit si elle est autorisee."""
    now = time.time() if now is None else now
    try:
        pipe = client.pipeline()
        pipe.zremrangebyscore(KEY, 0, now - WINDOW_SECONDS)   # oublie les anciennes
        pipe.zcard(KEY)                                       # compte la fenetre
        _, count = pipe.execute()
        if count >= MAX_SETPOINTS_PER_WINDOW:
            return {"allowed": False, "count": count,
                    "reason": f"Limite atteinte : {MAX_SETPOINTS_PER_WINDOW} consignes / {WINDOW_SECONDS} s"}
        pipe = client.pipeline()
        pipe.zadd(KEY, {f"{now}:{uuid.uuid4().hex[:8]}": now})
        pipe.expire(KEY, WINDOW_SECONDS)
        pipe.execute()
        return {"allowed": True, "count": count + 1}
    except redis.RedisError as exc:
        return {"allowed": False, "count": None,
                "reason": f"Redis indisponible, consigne bloquee par securite ({exc.__class__.__name__})"}
