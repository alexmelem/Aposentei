import json
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
from pathlib import Path
from core import compat, precos, servicos
SAIDA = Path(__file__).resolve().parents[2] / "frontend" / "src" / "servicos.generated.ts"
def main() -> None:
    dados = {
        "etapas": [{"numero": n, "nome": nome} for n, nome in servicos.ETAPAS],
        "perfis": {
            perfil: {
                "fluxo": compat.fluxo(perfil),
                "destaques": [s.slug for s in servicos.destaques(perfil)],
            }
            for perfil in servicos.PERFIS
        },
        "planos": compat.planos(),
        "pacotes": {},
    }
    SAIDA.write_text(
        "// gerado por backend/scripts/export_catalogo.py - nao editar\n"
        "export const CATALOGO = " + json.dumps(dados, ensure_ascii=False, indent=2, default=float) + " as const;\n",
        encoding="utf-8")
if __name__ == "__main__":
    main()
