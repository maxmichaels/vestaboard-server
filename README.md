# Vestaboard server

YAML-configured service that rotates plugin-driven displays on a Vestaboard using the [Local API](https://docs.vestaboard.com/docs/local-api/introduction) and the [`vesta`](https://pypi.org/project/vesta/) Python client.

## Local development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export VESTABOARD_LOCAL_API_KEY="your-key"
cp config.example.yaml config.yaml
pytest
python -m vestaboard_server
```

## Docker

Copy `config.example.yaml` to `config.yaml`, set `VESTABOARD_LOCAL_API_KEY`, then:

```bash
docker compose up --build
```

Use `network_mode: host` on the Pi so the container can reach `vestaboard.local` (or set `vestaboard.base_url` to your board’s IP).
