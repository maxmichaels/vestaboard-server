FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    VESTABOARD_CONFIG=/config/config.yaml

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir .

VOLUME ["/config"]

CMD ["python", "-m", "vestaboard_server"]
