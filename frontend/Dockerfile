# APEX Command Center Frontend
# Multi-stage: build with Node → serve with nginx

# =============================================================================
# Stage 1: Build the Vite app
# =============================================================================
FROM node:22-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# API calls go through nginx proxy on same origin
ENV VITE_API_BASE_URL=""

RUN npm run build

# =============================================================================
# Stage 2: Serve with nginx
# =============================================================================
FROM nginx:alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80
