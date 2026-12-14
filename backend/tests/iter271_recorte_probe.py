# Iter271: sonda em processo do recorte da prova (trecho do PDF com o dado marcado, não a 1ª página inteira).
import sys
sys.path.insert(0, "/app/backend")
import server  # noqa: E402

b = open("/tmp/cnis.pdf", "rb").read()
for usado in ["Vínculo AUTÔNOMO de 01/01/1987 a 31/05/1987", "Data de nascimento 19/10/1962", "texto sem dado"]:
    r = server._recorte_da_prova(b, usado)
    if not r:
        print(usado, "-> None")
        continue
    png, pg, txt = r
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(png))
    print(usado, "-> página", pg, "tamanho", im.size, "trecho:", txt[:160])
    im.save(f"/tmp/iter271_recorte_{pg}.png")
folha = server._folha_prova(r[0] if r else png, ["Prova 1: Vínculo", "Dado usado: x", "Documento: CNIS, página 2"])
print("folha PDF bytes", len(folha), folha[:4])
