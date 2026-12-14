# Iter276 adhoc: cenários no relatório (/relatorio simulação) e no parecer pdf/docx.
import io, sys, zipfile, re
sys.path.insert(0, "/app/backend/tests")
from test_iter276_prova_cenarios import _setup, _cleanup, API, db  # noqa: E402
from pypdf import PdfReader  # noqa: E402
d = _setup("p")
try:
    s = d["s"]; s.get(f"{API}/tempo/quadro", timeout=60)
    r = s.post(f"{API}/relatorio", json={"titulo": "TEST Simulação", "servico": "simulacao", "linhas": ["TEST"]}, timeout=60); print("rel", r.status_code, r.text[:80])
    rid = r.json()["rel_id"]
    for nome, url in (("relatorio", f"/relatorio/{rid}/pdf"), ("parecer_pdf", f"/conference/{d['cid']}/parecer?formato=pdf"), ("parecer_docx", f"/conference/{d['cid']}/parecer?formato=docx")):
        x = s.get(API + url, timeout=180); ct = x.headers.get("content-type") or ""
        if "pdf" in ct: txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(x.content)).pages)
        elif "word" in ct: txt = re.sub("<[^>]+>", " ", zipfile.ZipFile(io.BytesIO(x.content)).read("word/document.xml").decode())
        else: txt = x.text
        j = txt.find("Com e sem cada tipo")
        print(nome, x.status_code, ct[:40], "| cenarios:", j >= 0, "| <b> cru:", "<b>" in txt or "&lt;b&gt;" in txt, "|", txt[j:j+160].replace("\n", " | ") if j >= 0 else "")
    db.relatorios.delete_one({"rel_id": rid, "user_id": d["uid"]})
finally:
    _cleanup(d)
