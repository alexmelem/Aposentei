# Iter322: lista as cores (rg/RG) usadas nos PDFs de salários e carta do consumidor TEST_ (/tmp/iter322.json)
import json
import os
import re
import zlib
from collections import Counter

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
h = {"Authorization": f"Bearer {json.load(open('/tmp/iter322.json'))['token']}"}
for rota in ("relatorio-link", "carta-link"):
    u = requests.post(f"{BASE}/api/casos/meu-caso/salarios/{rota}", headers=h, timeout=60).json()["url"]
    c = requests.get(BASE + u, timeout=90).content
    import io
    from pypdf import PdfReader
    raw = b"".join(pg.get_contents().get_data() for pg in PdfReader(io.BytesIO(c)).pages if pg.get_contents())
    cores = Counter()
    for a, b_, c_ in re.findall(rb"([\d.]+) ([\d.]+) ([\d.]+) (?:rg|RG)", raw):
        cores["#%02X%02X%02X" % tuple(round(float(x) * 255) for x in (a, b_, c_))] += 1
    print(rota, len(c), cores.most_common(15))
    print(raw[:600])
