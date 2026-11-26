"""Demo : un agent envoie 8 consignes d'affilee, Redis en laisse passer 5 par minute."""
import time

from mcp_epics_server import apply_magnet_correction, redis_client
from rate_limiter import KEY

redis_client.delete(KEY)  # repart d'une fenetre vide pour la demo

consignes = [44.0, 46.5, 75.0, 47.0, 43.5, 48.0, 45.5, 44.0]  # 75 A : hors bornes
print("--- Agent IA : rafale de 8 consignes ---")
for i, valeur in enumerate(consignes, 1):
    res = apply_magnet_correction(valeur)
    detail = res.get("reason", f"appliquee : {res.get('applied_current')} A")
    print(f"{i}. consigne {valeur:5.1f} A -> {res['status']:13s} {detail}")

print("\nPause pour laisser le pod lisible dans les journaux...")
time.sleep(3600)
