"""Run a single tool directly, with no model involved.

    python scripts/test_tools.py                       # list tools and their schemas
    python scripts/test_tools.py get_volume
    python scripts/test_tools.py set_volume level=30
    python scripts/test_tools.py open_app name=Safari
    python scripts/test_tools.py run_shortcut "name=Morning Routine"
"""

import json
import sys

from jarvis.tools import default_registry


def parse_value(raw: str):
    try:
        return json.loads(raw)  # numbers, booleans
    except json.JSONDecodeError:
        return raw


def main() -> None:
    registry = default_registry()
    if len(sys.argv) < 2:
        for definition in registry.definitions():
            print(json.dumps(definition, indent=2))
        return
    name, pairs = sys.argv[1], sys.argv[2:]
    arguments = {key: parse_value(value) for key, value in (pair.split("=", 1) for pair in pairs)}
    result = registry.execute(name, arguments)
    print(("ERROR: " if result.is_error else "") + result.content)


if __name__ == "__main__":
    main()
