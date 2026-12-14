# Iter276 adhoc: laudo com início no meio do vínculo — conta como deficiente só a partir do início?
import sys, time
sys.path.insert(0, "/app/backend/tests")
from test_iter276_prova_cenarios import _setup, _cleanup, _quadro, _upload, _pdf  # noqa: E402
d = _setup("l")
try:
    _upload(d, "TEST_laudo.pdf", _pdf(["LAUDO MEDICO", "Paciente TEST It276 apresenta deficiencia fisica de grau moderado (CID T90)", "com inicio em 10/03/2010."]), "laudo")
    for _ in range(20):
        q = _quadro(d); ps = q["quadro"]["periodos"]
        if any(p["origem"] == "documento" for p in ps): break
        time.sleep(5)
    print([(p["descricao"][:20], p["tipo"], p.get("grau"), p["origem"], p["motivo"]) for p in ps])
    print("meses_por_tipo", q["quadro"].get("meses_por_tipo"), [(t["rotulo"], t["simples"]) for t in q["quadro"]["totais"]])
finally:
    _cleanup(d)
