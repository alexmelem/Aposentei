"""Iteration 103 edge probes (Etapa 14): encaminhar em confirmado, nova parte invalida decisão, manifesto malformado, pacote forjado."""
import hashlib
import io
import json
import sys
import zipfile

sys.path.insert(0, "/app/backend/tests")
import requests  # noqa: E402
import test_iteration103_billing_conflict_http as T  # noqa: E402

B = T.BASE
email, h = T._signup("edge")
oid = requests.post(f"{B}/offices", json={"name": "TEST It103 edge", "kind": "escritorio"}, headers=h).json()["office_id"]
h = {**h, "X-Office-Id": oid}
try:
    def case(t):
        return requests.post(f"{B}/office/cases", json={"title": t}, headers=h).json()["case_id"]
    a, b = case("TEST_A"), case("TEST_B")
    requests.post(f"{B}/office/cases/{a}/parties", json={"documento": "11222333000181", "papel": "cliente", "inicio": "2020-01-01"}, headers=h)
    requests.post(f"{B}/office/cases/{b}/parties", json={"documento": "11222333000262", "papel": "parte_contraria", "inicio": "2021-01-01"}, headers=h)
    requests.post(f"{B}/office/cases/{b}/versions", json={"artifact_type": "calculo", "content": {"x": 1}, "norm_version": "v1"}, headers=h)
    d = requests.post(f"{B}/office/cases/{b}/conflito/decisao", json={"decisao": "encaminhar", "motivo": T.MOTIVO}, headers=h)
    print("1 decide encaminhar confirmado:", d.status_code, d.text[:120])
    print("  GET case after encaminhar (expect 423):", requests.get(f"{B}/office/cases/{b}", headers=h).status_code)
    con = requests.post(f"{B}/office/cases/{b}/consent", json={"titular_nome": "TEST T", "destinatario": "Esc Y", "finalidade": "Encaminhar ao parceiro", "aceite": True}, headers=h).json()
    pk = requests.post(f"{B}/office/cases/{b}/package", json={"consent_id": con["consent_id"]}, headers=h)
    print("  package on confirmado+encaminhar (expect 200):", pk.status_code, pk.text[:150])
    # potencial with seguir, then add a new party -> must re-block
    c, e = case("TEST_C"), case("TEST_E")
    requests.post(f"{B}/office/cases/{c}/parties", json={"grupo": "TEST G1", "documento": "55666777000100", "papel": "cliente"}, headers=h)
    requests.post(f"{B}/office/cases/{e}/parties", json={"grupo": "TEST G1", "documento": "88999000000100", "papel": "parte_contraria"}, headers=h)
    print("2 seguir potencial:", requests.post(f"{B}/office/cases/{e}/conflito/decisao", json={"decisao": "seguir", "motivo": T.MOTIVO}, headers=h).status_code,
          "open:", requests.get(f"{B}/office/cases/{e}", headers=h).status_code)
    requests.post(f"{B}/office/cases/{e}/parties", json={"papel": "parte_contraria"}, headers=h)  # sem documento -> dado_ausente
    print("  after new party w/o doc, GET case (expect 423):", requests.get(f"{B}/office/cases/{e}", headers=h).status_code)
    # case with no parties at all
    f = case("TEST_F")
    print("3 case without parties conflito:", requests.get(f"{B}/office/cases/{f}/conflito", headers=h).json().get("tipo"), "GET:", requests.get(f"{B}/office/cases/{f}", headers=h).status_code)
    # malformed manifest
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("manifesto.json", json.dumps({"consent_id": "x", "arquivos": [{"foo": 1}]}))
        z.writestr("documentos/consentimento.json", json.dumps({"consent_id": "x"}))
    r = requests.post(f"{B}/office/import", files={"file": ("m.zip", buf.getvalue(), "application/zip")}, headers=h)
    print("4 malformed manifest (expect 422):", r.status_code, r.text[:100])
    r = requests.post(f"{B}/office/import", files={"file": ("m.zip", b"not a zip", "application/zip")}, headers=h)
    print("  not a zip:", r.status_code, r.text[:80])
    # forged package: change content and recompute all hashes
    if pk.status_code == 200:
        zz = requests.get(f"{B}/share/{pk.json()['token']}").content
        src = zipfile.ZipFile(io.BytesIO(zz))
        files = {n: src.read(n) for n in src.namelist()}
        man = json.loads(files["manifesto.json"])
        for n in list(files):
            if n.startswith("artefatos/"):
                files[n] = files[n].replace(b'"x":1', b'"x":999')
        man["arquivos"] = [{"nome": a["nome"], "sha256": hashlib.sha256(files[a["nome"]]).hexdigest()} for a in man["arquivos"]]
        canon = json.dumps(man["arquivos"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        man["sha256_conjunto"] = hashlib.sha256(canon.encode()).hexdigest()
        files["manifesto.json"] = json.dumps(man).encode()
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for n, bb in files.items():
                z.writestr(n, bb)
        r = requests.post(f"{B}/office/import", files={"file": ("f.zip", out.getvalue(), "application/zip")}, headers=h)
        print("5 forged package w/ recomputed hashes:", r.status_code, r.text[:160])
finally:
    for col in ("artifact_versions", "artifacts", "case_events", "office_cases", "office_members", "case_parties", "share_consents", "share_links", "credit_grants", "conflict_log", "offices", "read_log"):
        T.DB[col].delete_many({"office_id": oid})
    T.DB.case_heads.delete_one({"_id": f"conf:{oid}"})
    T.DB.users.delete_one({"email": email})
    print("cleanup", oid, "leftover TEST It103 offices:", T.DB.offices.count_documents({"name": {"$regex": "^TEST It103"}}))
