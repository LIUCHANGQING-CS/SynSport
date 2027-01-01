FROM node:22-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 synsport \
    && install -d -m 0700 -o synsport /app/data
COPY backend/ ./backend/
COPY --from=frontend /app/frontend/dist ./frontend/dist
USER synsport
ENV SYNSPORT_DB=/app/data/synsport.sqlite3
EXPOSE 8000
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

