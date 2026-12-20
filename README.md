# Aposentei!

Aplicativo e site para previdência e gestão. Há três perfis profissionais autônomos, cada um com a sua assinatura:

| Perfil | Para quem | Destaques |
|---|---|---|
| **Aposentei! Jurídico** (`escritorio`) | Advogados e escritórios | CNIS e PPP, diagnóstico do caso, pedidos, recursos, peças e ações na Justiça, prazos do DJEN |
| **Aposentei! Contador** (`contabil`) | Contadores e contabilidades | Folha, ponto, eSocial, enquadramento, compensações e retenções, serviços do trabalhador, leitura do CNIS |
| **Aposentei! Empresa** (`empresa`) | Empresas | PDV e caixa, estoque/Kardex, Ordem de Serviço, NFC-e, folha, ponto, VA e PLR, PPP e autuações |

Há também dois perfis derivados, gratuitos e ligados a um espaço: **cliente** (do escritório) e **funcionário** (da empresa; entra com CPF e PIN, com acesso a ponto, holerites, férias e documentos). A pessoa física (`consumidor`) segue com os serviços pessoais.

## Regras de negócio principais

- **Uma assinatura por perfil.** Cada espaço usa só a própria assinatura e os próprios créditos (`_office_cobranca` não empresta mais entre espaços).
  - Desconto multiperfil do mesmo dono: o 1º perfil paga preço cheio, o 2º tem 10% e o 3º em diante 20%, pela ordem de criação do espaço (`_desconto_multiperfil`). Vale em pedidos novos e renovações.
  - Planos: Básico, Intermediário e Pró. Ciclos mensal, semestral (−10%) e anual (−20%).
- **Funções por perfil.** O padrão está em `backend/espacos.py` (matriz serviço × perfil mais `MODULOS`).
  - A equipe interna liga e desliga funções por perfil em **Gestão do app › Funções por perfil** (`/admin/perfil-funcoes`; coleção `perfil_funcoes`; relido a cada 30 s).
  - Um serviço fora do perfil é recusado com `TR-09`. Um módulo desligado também é recusado em `office_ctx`.
  - Divisão aprovada (dez/2026):
    - Peças e recursos judiciais só no Jurídico.
    - DJEN só no Jurídico.
    - A Empresa tem tempo especial por função, tese para auto de infração e simulação de desoneração.
    - O Contador tem leitura do CNIS.
- **Vitrine por perfil.** `GET /api/planos/perfis` (público) lista módulos, serviços, funções compartilhadas e preço "a partir de" de cada perfil. A tela de planos mostra isso antes de assinar.
- **App instalado.** O header `X-Superficie: app` só libera PDV, caixa, OS e consulta de estoque para a Empresa. O resto dos perfis profissionais é usado pelo site.
- **PDV.** Caixa com abertura, sangria e fechamento. Vendas com leitor de código (câmera, USB ou Bluetooth), crediário e integração com Financeiro e estoque. Funciona offline com fila (`src/utils/filaOffline.tsx`).
  - Desfazer venda devolve o estoque, tira do caixa e do Financeiro e volta a OS para cobrar.
  - NFC-e da venda via ACBr. Com nota emitida, "Cancelar NFC-e e venda" cancela na SEFAZ (até 30 min, motivo de 15 ou mais letras) e desfaz a venda.
  - Impressão do cupom em 58 ou 80 mm. Bluetooth depende do app da impressora no Android ou de AirPrint no iPhone.
- **Ordem de Serviço.** Tem funcionário responsável, aceite dele, conferência da empresa e cobrança no caixa. Aceita peças do estoque e tem relatórios por mês e por funcionário.
- **Folha.** VA (desconto de até 20%), PLR (% do lucro proporcional ao salário ou valor fixo, com recibo em PDF), ponto com tolerância, falta ou abatimento e banco de horas.

## Arquitetura

```
backend/    FastAPI (async) + MongoDB (motor). Tudo sob /api.
  server.py       rotas e regras (arquivo principal)
  espacos.py      perfis, matriz de serviços, MODULOS e ajustes da equipe
  cobranca.py     planos, ciclos, pedidos, créditos e renovação
  folha.py, ponto.py, core/…  cálculos de folha, ponto, fiscal, preços etc.
  tests/          pytest e simulações (sim_pdv.py, sim_etapa2.py)
frontend/   Expo + expo-router (TypeScript)
  app/            telas (pdv.tsx, os.tsx, planos.tsx, escritorio.tsx, admin/…)
  src/components/ componentes (pdv/, planos/VitrinePerfis.tsx, home/, office/…)
  src/utils/      api, nomePerfil.ts, filaOffline.tsx, cupom.ts, numero.ts…
memory/     PRD.md (histórico), test_credentials.md, specs/
```

Integrações: Asaas (cobrança, Conta Digital e autorização externa), ACBr API (NF-e, NFC-e e NFS-e), Autentique (assinatura eletrônica), WhatsApp conectado da empresa, Resend (e-mail), IA (Claude/OpenAI; Gemini opcional) e armazenamento de objetos.

## Rodando

O supervisor do pod roda tudo:

```bash
sudo supervisorctl restart backend expo
cd /app && ./scripts/build_web.sh          # build web, obrigatório antes de entregar mudanças de frontend
cd /app/backend && python tests/sim_pdv.py  # simulação do PDV
cd /app/backend && python -m pytest -q -n 0 tests/test_iter421_perfil_funcoes.py
```

- O app chama `EXPO_PUBLIC_BACKEND_URL + "/api/..."`. Nunca use localhost, porta ou caminho relativo.
- Logs: `/var/log/supervisor/backend.err.log` e `/var/log/supervisor/expo.err.log`.
- Logins de teste: `memory/test_credentials.md`.

## Regras do ambiente

- Nunca editar `metro.config.js`, `scripts/**`, `tsconfig.json`, `eslint.config.js`, `backend/pytest.ini` nem as chaves de plataforma dos `.env` (`MONGO_URL`, `EXPO_PACKAGER_*`).
- Backend em `0.0.0.0:8001`; todas as rotas com prefixo `/api`.
- Chaves só no backend (variáveis de ambiente). Nada secreto no app ou em `EXPO_PUBLIC_*`.
- MongoDB: sem drop. Exclusão só pontual e filtrada (testes limpam apenas os registros `TEST_` criados).
- Pacotes do app: `yarn expo install <pacote>`. Pacotes Python: instalar e atualizar `requirements.txt` com `pip freeze`.
- Cores das telas vêm de `frontend/src/theme.ts`.
