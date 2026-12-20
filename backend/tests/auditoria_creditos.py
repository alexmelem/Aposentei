"""Auditoria: rotas que chamam IA (ou serviço externo pago) sem passar por débito de crédito. Só lê o código."""
import ast
import sys
from collections import defaultdict

ARQ = sys.argv[1] if len(sys.argv) > 1 else "/app/backend/server.py"
src = open(ARQ, encoding="utf-8").read()
tree = ast.parse(src)

DEBITO = {"_cobrar_ferramenta", "_cobrar_leitura_ia", "_crm_cobrar", "consumir", "debitar", "ia_debitar", "debitar_extra", "_conf_consumir", "_nf_uso", "_cob_consumir", "_espaco_consumir", "_franquia_debitar",
          "_pf_consumir", "_uso_consumir", "_debitar_credito", "_creditos_debitar", "_consumir_credito", "consumir_credito", "_pacote_debitar"}
PAGO = {"_pago", "_ilim_pf_ativo", "_conf_consumir", "_pedido_pago", "_servico_pago", "_exigir_pago", "_pago_ou_assinante", "_assinante", "_exigir_assinatura", "_tem_acesso_pago"}


def chamadas(fn):
    out, franq = set(), False
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            f = n.func
            nome = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if nome == "_franquia_uso" and not any(k.arg == "so_conferir" and isinstance(k.value, ast.Constant) and k.value.value for k in n.keywords):
                franq = True
            if nome:
                out.add(nome)
    return out, franq


defs, rotas = {}, []
for n in ast.walk(tree):
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
        cs, fr = chamadas(n)
        defs.setdefault(n.name, [set(), False])
        defs[n.name][0] |= cs
        defs[n.name][1] |= fr
        for d in n.decorator_list:
            if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name) and d.func.value.id == "api" and d.args and isinstance(d.args[0], ast.Constant):
                deps = ast.unparse(n.args)
                rotas.append((d.func.attr.upper(), d.args[0].value, n.name, n.lineno, "require_admin" in deps or "require_staff" in deps, deps))


def alcanca(nome, alvo, vistos=None):
    vistos = vistos if vistos is not None else set()
    if nome in vistos or nome not in defs:
        return False
    vistos.add(nome)
    cs, fr = defs[nome]
    if alvo(nome, cs, fr):
        return True
    return any(alcanca(c, alvo, vistos) for c in cs)


usa_ia = lambda n, cs, fr: "LlmChat" in cs or "send_message" in cs and n != "_instalar_medidor_ia"
debita = lambda n, cs, fr: fr or bool(cs & DEBITO)
pago = lambda n, cs, fr: bool(cs & PAGO)

res = defaultdict(list)
for met, cam, nome, ln, admin, deps in rotas:
    if not alcanca(nome, usa_ia, set()):
        continue
    if admin:
        res["admin"].append((met, cam, ln))
    elif alcanca(nome, debita, set()):
        res["debita"].append((met, cam, ln))
    elif alcanca(nome, pago, set()):
        res["pago_antes"].append((met, cam, ln))
    else:
        res["SEM_DEBITO"].append((met, cam, ln, "office_ctx" in deps, "get_user" in deps or "user=" in deps))
for k in ("debita", "pago_antes", "admin"):
    print(k, len(res[k]))
print("SEM_DEBITO", len(res["SEM_DEBITO"]))
for x in res["SEM_DEBITO"]:
    print("  ", *x)
