# Frontend Aposentei! (Expo web) — diretório-base /frontend
# A URL pública do backend entra no build: EXPO_PUBLIC_BACKEND_URL (ex.: https://api.seudominio.com.br, sem /api no fim)
FROM node:20-bookworm-slim AS build
WORKDIR /app
ARG EXPO_PUBLIC_BACKEND_URL
ARG EXPO_PUBLIC_REVENUECAT_IOS_API_KEY=""
ARG EXPO_PUBLIC_REVENUECAT_ANDROID_API_KEY=""
ENV EXPO_PUBLIC_BACKEND_URL=$EXPO_PUBLIC_BACKEND_URL \
    EXPO_PUBLIC_REVENUECAT_IOS_API_KEY=$EXPO_PUBLIC_REVENUECAT_IOS_API_KEY \
    EXPO_PUBLIC_REVENUECAT_ANDROID_API_KEY=$EXPO_PUBLIC_REVENUECAT_ANDROID_API_KEY \
    CI=1
RUN corepack enable
COPY package.json yarn.lock ./
COPY scripts ./scripts
RUN yarn install --frozen-lockfile --network-timeout 600000
COPY . .
RUN test -n "$EXPO_PUBLIC_BACKEND_URL" || (echo "Defina EXPO_PUBLIC_BACKEND_URL" && exit 1)
RUN npx expo export --platform web --output-dir dist

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
