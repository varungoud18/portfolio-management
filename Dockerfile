FROM python:3.11.9-slim-bookworm
WORKDIR /app
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY pyproject.toml ./
COPY src ./src
COPY tests ./tests
ENV PYTHONPATH=/app/src
CMD ["sh", "-c", "python -m pytest -q && python -m apms"]
