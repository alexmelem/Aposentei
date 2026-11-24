# Iteration 66: in-process check — contract text retro % for guiado plan with promo code (adh.retro_pct=8 vs config 10).
import asyncio
import sys

sys.path.insert(0, "/app/backend")
import server  # noqa: E402


async def main():
    cfg = await server._get_config()
    for plan, lawyer in (("guiado", False), ("juridico", True)):
        c = dict(cfg)
        c["retro_pct"] = 8.0 if not lawyer else 16.0  # what _generate_legal_docs sets from adhesion.retro_pct
        c["_price"], c["_n"], c["_plan"], c["_scheduled_for"] = 2000.0, 12, plan, None
        user = {"user_id": "x", "name": "TEST", "email": "t@e.com", "cpf": "52998224725"}
        texts = server._legal_texts(user, c, "benefício", lawyer)
        blob = " ".join(" ".join(p if isinstance(p, str) else str(p) for p in paras) for _, _, paras in texts)
        import re
        print(plan, "percentuais no contrato:", sorted(set(re.findall(r"(\d+(?:[.,]\d+)?)% \(por cento\)", blob))))


asyncio.run(main())
