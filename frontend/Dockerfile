FROM node:24.3-bookworm-slim

WORKDIR /app

# URL pública do backend (sem /api no fim), entra no build do app web
ARG EXPO_PUBLIC_BACKEND_URL
ENV EXPO_PUBLIC_BACKEND_URL=$EXPO_PUBLIC_BACKEND_URL

COPY package.json ./
# o "preinstall" do package.json roda ./scripts/cmd-guard.js: a pasta precisa existir antes do yarn install
COPY scripts ./scripts

RUN corepack enable && yarn install --network-timeout 600000

COPY . .

RUN npx expo export --platform web

RUN npm install -g serve

EXPOSE 3000

CMD ["serve", "-s", "dist", "-l", "3000"]
