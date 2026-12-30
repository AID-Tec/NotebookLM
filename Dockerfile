# Usado só pelo Railway: o montador padrão dele perde o que o pip instala ("uvicorn: command not found").
# O Render continua com o render.yaml.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md notebooks.yaml ./
COPY src ./src
RUN pip install --no-cache-dir -e .
CMD ["/bin/sh", "-c", "exec uvicorn notebooklm_hub.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
