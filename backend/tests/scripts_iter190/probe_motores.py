import sys; sys.path.insert(0, "/app/backend")
from datetime import date
import motores as m
for slug, mo in m.MOTOR_DE.items():
    e = m.esquema(mo)
    try:
        r = m.rodar(mo, {}, date(2026, 12, 10), None)
        print(slug, "EMPTY ok roteiro", len(r["roteiro"]))
    except Exception as ex:
        print(slug, "EMPTY err", type(ex).__name__, str(ex)[:80], "| campos:", [ (f["id"], f.get("tipo")) for f in e.get("campos", [])][:8], "tabela:", [f["id"] for f in e.get("tabela", [])][:6], "ex:", list(e.keys()))
print(m._res("t", [], [], [])["roteiro"])
