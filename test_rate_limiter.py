import fakeredis

import rate_limiter
from rate_limiter import allow_setpoint


def test_limite_par_fenetre():
    r = fakeredis.FakeRedis()
    resultats = [allow_setpoint(r, now=1000 + i)["allowed"] for i in range(7)]
    assert resultats == [True] * 5 + [False] * 2


def test_fenetre_glissante():
    r = fakeredis.FakeRedis()
    for i in range(5):
        allow_setpoint(r, now=1000 + i)
    assert allow_setpoint(r, now=1000 + rate_limiter.WINDOW_SECONDS + 1)["allowed"]


def test_fail_closed_si_redis_absent():
    r = rate_limiter.redis.Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2)
    res = allow_setpoint(r)
    assert res["allowed"] is False and "indisponible" in res["reason"]
