# Stage 1: Build Mobile-First Web/PWA Frontend
FROM node:22-alpine AS web-builder
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/index.html web/vite.config.ts web/tsconfig.json web/tailwind.config.js web/postcss.config.js ./
COPY web/public ./public
COPY web/src ./src
RUN npm run build

# Stage 2: Production FastAPI Backend + Built Web App + APK Downloads
FROM python:3.12-slim
WORKDIR /app

# Install backend dependencies
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend source, built frontend dist, and APK release
COPY backend /app/backend
COPY --from=web-builder /build/web/dist /app/web/dist
COPY releases /app/releases

WORKDIR /app/backend
ENV PYTHONPATH=/app/backend
ENV PYTHONUNBUFFERED=1

EXPOSE 10000

# Bind Render's dynamic $PORT (falls back to 10000); tables & seed bootstrap idempotently in lifespan
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
