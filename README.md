# Vestaboard server

YAML-configured service that rotates plugin-driven displays on a Vestaboard using the [Local API](https://docs.vestaboard.com/docs/local-api/introduction) and the [`vesta`](https://pypi.org/project/vesta/) Python client.

**Plugins:** see [docs/PLUGINS.md](docs/PLUGINS.md) for the `@plugin` decorator, return type, YAML `args`, and sample code.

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

Copy `config.example.yaml` to `config.yaml`. Put your Local API key where **Compose** can see it (not only in your IDE):

1. **Recommended:** copy `.env.example` to `.env` in the project root and set `VESTABOARD_LOCAL_API_KEY=...`. Docker Compose loads `.env` automatically and passes the variable into the container.
2. Or **export** in the same terminal you use for Compose: `export VESTABOARD_LOCAL_API_KEY='...'`.

The name inside `config.yaml` (`vestaboard.local_api_key_env`, default `VESTABOARD_LOCAL_API_KEY`) must match the variable **inside the container**. Confirm:

```bash
docker compose run --rm --no-deps vestaboard-server env | grep VESTA
```

Then:

```bash
docker compose up --build
```

Use `network_mode: host` on the Pi so the container can reach `vestaboard.local` (or set `vestaboard.base_url` to your board’s IP). On **Docker Desktop** (Mac/Windows), `host` networking behaves differently than on Linux; for desktop tests you may need `vestaboard.base_url` set to the board’s LAN IP.
