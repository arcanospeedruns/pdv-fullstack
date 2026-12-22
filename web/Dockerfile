FROM node:24-alpine AS builder
WORKDIR /app
# Dependências antes do código: mudar o código não reinstala tudo.
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# A imagem final só tem o nginx e os arquivos prontos, sem Node.
FROM nginxinc/nginx-unprivileged:1.30-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
