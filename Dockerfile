FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --only-binary=:all: -r /app/requirements.txt
COPY LICENSE /app/LICENSE
COPY THIRD_PARTY_NOTICES.md /app/THIRD_PARTY_NOTICES.md
COPY docs/licenses/Vue-MIT.txt /app/licenses/Vue-MIT.txt
COPY src/ /app/
COPY --from=frontend /build/dist /app/static
RUN mkdir -p /data && chown 65534:65534 /data
ARG LUCEA_BUILD_REVISION=
ENV LUCEA_BUILD_REVISION=${LUCEA_BUILD_REVISION} PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LUCEA_BIND=0.0.0.0 LUCEA_DB=/data/core.sqlite LUCEA_ARCHIVE=/archive
USER 65534:65534
CMD ["python", "app.py"]
