# Deploy do Aposentei! em VPS próprio (Dokploy + Docker + MongoDB)

O projeto não depende mais de pacotes privados. Tudo em `backend/requirements.txt` vem do PyPI público.

## 1. MongoDB (fornecido pelo Dokploy, fora do código)
1. No Dokploy: **Create Service → Database → MongoDB**.
2. Copie a *Internal Connection URL* (ex.: `mongodb://usuario:senha@aposentei-mongo:27017`).
3. No backend use `DATABASE_URL=<essa URL>/aposentei?authSource=admin` (ou deixe a URL sem banco e defina `DB_NAME=aposentei`).

## 2. Backend — diretório-base `/backend`
1. **Create Service → Application**, fonte: o repositório Git, branch `main`.
2. Build Type: **Dockerfile**, Build Path / diretório-base: `/backend` (o `Dockerfile` já está lá).
   Se preferir Nixpacks/Buildpack, o `Procfile` também está pronto:
   `web: uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}`
3. Variáveis de ambiente: copie de `.env.example` (seção Backend) e preencha. Obrigatórias:
   `DATABASE_URL`, `JWT_SECRET`, `PROTOCOL_VAULT_KEY` (base64 de 32 bytes), `ADMIN_EMAIL`, `ADMIN_PASSWORD`.
   Para IA: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` e `GEMINI_API_KEY`.
4. **Volumes**: monte um volume persistente em `/data/uploads` (documentos e PDFs enviados; `STORAGE_MODE=local`).
5. **Domains**: ex. `api.seudominio.com.br`, porta do container **8000**, HTTPS ligado.
6. Comando de início (já no Dockerfile): `uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}`.
7. Teste: `https://api.seudominio.com.br/api/catalogo` deve responder 200.
8. Webhooks externos devem apontar para o novo domínio:
   - Asaas: `https://api.seudominio.com.br/api/webhooks/asaas`;
   - RevenueCat, Meta, Evolution e Z-API: o mesmo domínio novo.

## 3. Frontend — diretório-base `/frontend`
O frontend web é o Expo exportado como site estático e servido pelo nginx.
1. **Create Service → Application**, Build Type **Dockerfile**, diretório-base `/frontend`.
2. **Build Arguments** (entram no build; o app lê só a URL pública, nunca localhost):
   - `EXPO_PUBLIC_BACKEND_URL=https://api.seudominio.com.br` (sem `/api` no fim);
   - `EXPO_PUBLIC_REVENUECAT_IOS_API_KEY` e `EXPO_PUBLIC_REVENUECAT_ANDROID_API_KEY` (opcionais).
3. **Domains**: ex. `app.seudominio.com.br`, porta do container **3000** (servido pelo `serve`).
4. Os apps de celular (Android/iOS) continuam sendo gerados pelo EAS/Expo, com a mesma variável `EXPO_PUBLIC_BACKEND_URL` apontando para o backend novo.

## 4. Teste local antes de subir
```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL="mongodb://localhost:27017/aposentei" JWT_SECRET=troque \
       PROTOCOL_VAULT_KEY=$(python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())") PORT=8000
uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}
```

## 5. O que muda fora da plataforma original
| Recurso | No VPS | Variáveis |
|---|---|---|
| IA de texto, chat, análises e peças | LiteLLM (público) com as APIs oficiais da Anthropic, OpenAI e Gemini, com troca automática entre elas | `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `IA_MODELOS` |
| Leitura de documentos (fotos e PDFs) | Gemini (chave salva no painel ou `GEMINI_API_KEY`) e Claude de reserva | iguais às de cima |
| Voz (fala para texto, texto para fala) | API oficial da OpenAI | `OPENAI_API_KEY` |
| Geração de imagens | API oficial do Gemini | `GEMINI_API_KEY` |
| Arquivos enviados | Disco do container (volume persistente) | `STORAGE_MODE=local`, `STORAGE_DIR` |
| E-mail | Resend oficial | `RESEND_API_KEY`, `EMAIL_FROM` |
| Avisos no celular (push) | **Não disponível no VPS**: dependia do serviço de push da plataforma original. O app funciona normalmente sem ele | — |
| Arquivos antigos | Os documentos já enviados no ambiente original não são copiados sozinhos para o disco novo | — |

`IA_MODELOS` serve para trocar um nome de modelo pelo nome oficial do provedor, caso ele não exista na sua conta. Exemplo:
`{"claude-sonnet-5-5":"<sonnet oficial>","claude-haiku-5-5":"<haiku oficial>","gpt-5.2":"<gpt oficial>","gemini-3-flash-preview":"<gemini flash oficial>","gemini-3.1-pro-preview":"<gemini pro oficial>","gemini-3.1-flash-image-preview":"<gemini imagem oficial>"}`
Confira os nomes exatos na página de modelos de cada provedor. Sem esse ajuste, um nome inexistente faz a IA responder com erro, e o backend avisa no log ao iniciar.
