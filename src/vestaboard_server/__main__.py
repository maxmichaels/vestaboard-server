from __future__ import annotations

import logging
import os
import sys

from vesta import LocalClient

from vestaboard_server.config import import_plugin_modules, load_config
from vestaboard_server.context import make_context
from vestaboard_server.runner import run_blocking


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    log = logging.getLogger("vestaboard_server")

    path = os.environ.get("VESTABOARD_CONFIG", "config.yaml")
    cfg = load_config(path)

    import_plugin_modules(cfg.plugin_modules)

    client = LocalClient(cfg.vestaboard.local_api_key, base_url=cfg.vestaboard.base_url)
    if not client.enabled:
        log.error("Local API key missing after config load")
        sys.exit(2)

    ctx = make_context(log)
    log.info("Starting Vestaboard server (config=%s)", path)
    run_blocking(cfg, ctx, client)


if __name__ == "__main__":
    main()
