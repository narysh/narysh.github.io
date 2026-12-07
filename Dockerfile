FROM node:24-bookworm-slim AS frontend
WORKDIR /build/site
COPY site/package.json site/package-lock.json ./
RUN npm ci
COPY site/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ./
COPY casino.py ./
COPY casino/ ./casino/
COPY --from=frontend /build/site/dist ./site/dist
RUN useradd --create-home appuser && mkdir instance && chown appuser:appuser instance
USER appuser
ENV PORT=10000 PYTHONUNBUFFERED=1 COOKIE_SECURE=1
EXPOSE 10000
CMD ["sh", "-c", "exec waitress-serve --host=0.0.0.0 --port=$PORT --call casino:create_app"]
