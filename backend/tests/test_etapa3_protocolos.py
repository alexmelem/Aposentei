"""Etapa 3 (RQ-015 a RQ-023): quatro protocolos com total independente, sem soma cruzada, blocos amostráveis e cascata de impedimento."""
import ast
import sys
from pathlib import Path

sys.path.insert(0, "/app/backend")
import protocolos as P  # noqa: E402


def test_rq015_totais_separados():
    assert {p: P.total(p) for p in P.protocolos()} == {"documental": 106, "pagamento": 21, "exposicao": 24, "auto_infracao": 18}


def test_rq016_documental_cnis_ppp():
    assert P.total_por_documento("documental") == {"CNIS": 48, "PPP_FORMAL": 30, "PPP_CONTEUDO": 28}


def test_rq017_sem_codigo_repetido():
    codes = [p["codigo"] for pid in P.protocolos() for p in P._pontos(pid)]
    assert len(codes) == len(set(codes)) == 169


def test_rq018_sem_soma_cruzada():
    """Nenhuma função do módulo soma dois protocolos: não existe total geral e nenhuma chamada a total() é somada a outra."""
    tree = ast.parse(Path("/app/backend/protocolos.py").read_text())
    names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    assert not names & {"total_geral", "total_todos", "soma_protocolos"}
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            calls = [c for c in (n.left, n.right) if isinstance(c, ast.Call) and getattr(c.func, "id", "") == "total"]
            assert len(calls) < 2, "soma de dois totais encontrada"
    src = Path("/app/backend/server.py").read_text()
    assert "_proto.total(" in src and "sum(_proto.total" not in src


def test_rq019_total_nao_e_constante():
    src = Path("/app/backend/protocolos.py").read_text()
    for n in ("106", "21", "24", "18", "48", "58"):
        assert f"= {n}" not in src and f"return {n}" not in src


def test_rq020_todo_bloco_tem_amostravel():
    for pid in P.protocolos():
        assert P.blocos_sem_amostravel(pid) == []


def test_rq021_busca_por_codigo():
    assert P.buscar("PF-30")["documento"] == "PPP_FORMAL" and P.buscar("AI-18")["protocolo"] == "auto_infracao"


def test_rq022_cascata_impedimento_documento_e_bloco():
    r = P.avaliar("documental", {"CN-01": "impedido"})["estados"]
    assert all(r[f"CN-{i:02d}"] == "impedido_documento" for i in range(1, 49))
    assert r["PF-01"] == "nao_verificavel"  # o impedimento do CNIS não atinge o PPP
    blk = P.buscar("CN-07")  # 1º ponto do bloco de vínculos
    r2 = P.avaliar("documental", {"CN-07": "impedido", "CN-02": "ok"})["estados"]
    assert all(r2[c] == "impedido_bloco" for c in P.por_bloco("documental")[f"CNIS::{blk['bloco']}"])
    assert r2["CN-02"] == "ok" and r2["CN-19"] == "nao_verificavel"


def test_rq023_ausencia_nao_e_zero():
    r = P.avaliar("pagamento", {})
    assert r["total"] == 21 and set(r["estados"].values()) == {"nao_verificavel"}
