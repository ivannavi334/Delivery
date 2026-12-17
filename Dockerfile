FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir poetry==2.4.2
COPY pyproject.toml poetry.lock ./
RUN poetry install --only main --no-root
COPY src/ src/
