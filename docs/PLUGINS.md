# Writing display plugins

Plugins are plain Python callables registered with a **decorator**. The server imports the modules listed in `config.yaml` under `plugin_modules`, which runs the decorators and fills an internal registry. When a scheduled plugin is active, the server calls your function, takes the returned **6×22 character grid**, and sends it to the Vestaboard **Local API** via the [`vesta`](https://pypi.org/project/vesta/) library.

## Decorator: `@plugin`

Import **`plugin`** from `vestaboard_server.plugins.api` and apply it to your display function.

| Argument | Required | Meaning |
|----------|----------|---------|
| `plugin_id` | Yes | Stable string id; must match `schedule.displays[].plugin_id` in YAML. |
| `description` | No | Short human-readable summary (for docs / debugging). |
| `output_format` | No | How the return value is interpreted. Only **`OutputFormat.FULL_BOARD`** is supported today (default). |

```python
from vestaboard_server.plugins.api import plugin
from vestaboard_server.registry import OutputFormat  # optional explicit import

@plugin("my_id", description="What this display shows")
def run(ctx, **kwargs):
    ...

# Equivalent default output format:
@plugin("my_id", output_format=OutputFormat.FULL_BOARD)
def run(ctx, **kwargs):
    ...
```

Rules:

- **`plugin_id` must be unique.** Importing two modules that register the same id raises **`ValueError`**.
- The decorator runs **at import time**, so the module must appear under **`plugin_modules`** in config or the server will never register your plugin.

## Function signature and return value

```text
def your_display(ctx: PluginContext, **kwargs) -> Rows:
    ...
```

- **`ctx`**: A **`PluginContext`** (see below). Always passed as the **first positional** argument.
- **`kwargs`**: Built from the YAML mapping **`schedule.displays[].args`** for that display entry. Keys are names; values are whatever YAML allows (strings, numbers, booleans, nested mappings, etc.).
- **Return type**: For `OutputFormat.FULL_BOARD`, return **`vesta.chars.Rows`**: a **`list` of 6 rows**, each a **`list` of 22 `int`** character codes (see Vestaboard [character codes](https://docs.vestaboard.com/docs/characterCodes)). The server calls Vesta’s **`validate_rows`** before sending; wrong dimensions raise **`ValueError`**.

### `PluginContext`

Defined in `vestaboard_server.context`:

| Field | Type | Use |
|-------|------|-----|
| **`log`** | `logging.Logger` | Log messages for your plugin (`info`, `warning`, `error`, …). |
| **`http_get_json`** | `(url: str) -> Any` | GET JSON from a URL (stdlib + JSON). **In unit tests, replace this** with a stub to avoid network I/O. |

## Wiring: YAML

1. **`plugin_modules`** — Add the import path of the module that defines your `@plugin` (repeat for multiple packages).

```yaml
plugin_modules:
  - vestaboard_server.plugins.weather
  - my_package.my_vestaboard_plugins
```

2. **`schedule.displays`** — Reference `plugin_id`, choose one or more **`run_at`** times, and pass **`args`**; they become **`kwargs`** on each call.

```yaml
schedule:
  displays:
    - plugin_id: hello
      run_at:
        - "08:00"
        - "12:30"
      refresh_interval_seconds: 60
      args:
        message: "DOG PARK AT 3"
        urgent: true
```

- **`run_at`**: One or more local times of day when this plugin should become active. The plugin stays on the board until the next scheduled plugin starts.
- **`refresh_interval_seconds`**: While this display is active, how long to wait between **re-running** the plugin and pushing a new frame.

## Building the board (Vesta)

Use the **`vesta`** helpers so you do not hand-count character codes for letters:

- **`vesta.Color`**, **`vesta.encode_row`**, **`vesta.encode_text`**
- Shared layout helpers in this repo: **`vestaboard_server.board`** (`blank_board`, `labeled_line_truncated`, `paint_patch`, …)
- **`vestaboard_server.text.sanitize_vestaboard_text`** — Restrict text to characters the board can render; optional trimming.

The bundled **`weather`** plugin under `vestaboard_server.plugins.weather` is a full example (HTTP + multi-row layout + sprites).

### Sample: minimal static message

This plugin centers a message passed from YAML. It uses **`encode_text`** so you do not build the grid by hand.

```python
# File: my_package/my_vestaboard_plugins.py  (or any module on PYTHONPATH)

from __future__ import annotations

from typing import Any

from vesta import Color, encode_text
from vesta.chars import Rows

from vestaboard_server.context import PluginContext
from vestaboard_server.plugins.api import plugin


@plugin("hello", description="Centered message from config args")
def hello_board(ctx: PluginContext, **kwargs: Any) -> Rows:
    raw = str(kwargs.get("message", "HELLO")).upper()
    ctx.log.info("Rendering hello plugin: %s", raw)

    rows: Rows = encode_text(
        raw,
        align="center",
        valign="middle",
        fill=Color.BLANK,
    )
    return rows
```

**Example config:**

```yaml
plugin_modules:
  - my_package.my_vestaboard_plugins

schedule:
  displays:
    - plugin_id: hello
      run_at: "09:00"
      refresh_interval_seconds: 300
      args:
        message: "BACK IN 10 MIN"
```

### Sample: full board with color chips (manual grid)

```python
from __future__ import annotations

from typing import Any

from vesta import Color, encode_row
from vesta.chars import COLS, ROWS, Rows

from vestaboard_server.context import PluginContext
from vestaboard_server.plugins.api import plugin


@plugin("stripe", description="Demo: colored stripes")
def stripe_board(ctx: PluginContext, **kwargs: Any) -> Rows:
    accent = int(kwargs.get("accent_color", Color.RED))
    rows: Rows = []
    for r in range(ROWS):
        text = f"{{{accent}}} ROW {r}" if r % 2 == 0 else "WHITE STRIPE"
        fill = Color.WHITE if r % 2 == 0 else Color.BLANK
        rows.append(encode_row(text, align="left", fill=fill))
    assert len(rows) == ROWS and all(len(row) == COLS for row in rows)
    return rows
```

(For production, prefer helpers in `vestaboard_server.board` and `sanitize_vestaboard_text` so lines stay within **22** columns.)

## Packaging and deployment

- **Local dev**: Install your package editable (`pip install -e .`) so `plugin_modules` resolves.
- **Docker**: Install the package in the image (`COPY` + `pip install`) or mount code and set `PYTHONPATH`; ensure `plugin_modules` lists an import path that exists **inside the container**.

## Tests

Pass a **`PluginContext`** with a fake **`http_get_json`** when testing HTTP clients. Call **`vestaboard_server.runner.render_display`** with a **`DisplayConfig`** that matches your `plugin_id` and `args`. See **`tests/test_weather_plugin.py`** in this repository.

When running tests that re-import plugins, the project’s **`conftest.py`** resets the registry and reloads known plugin modules so each test gets a clean registry.

## Future output formats

`OutputFormat` may gain new values later (for example structured rows that the server lays out). Until then, only **`FULL_BOARD`** is valid for `@plugin`.
