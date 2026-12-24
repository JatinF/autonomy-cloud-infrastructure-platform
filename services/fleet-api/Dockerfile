FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY shared ./shared
COPY services ./services
RUN pip install --no-cache-dir .

ENV PYTHONPATH=/app:/app/src
RUN useradd --uid 10001 --no-create-home app && mkdir -p data reports && chown -R app data reports
USER 10001

EXPOSE 8000
CMD ["uvicorn", "main:app", "--app-dir", "services/fleet-api/src", "--host", "0.0.0.0", "--port", "8000"]
