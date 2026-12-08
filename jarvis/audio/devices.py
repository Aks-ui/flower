"""Find audio devices by (part of) their name, e.g. 'Brio' or 'Pebble'."""

from __future__ import annotations

import logging

import sounddevice as sd

log = logging.getLogger(__name__)


def list_devices() -> str:
    return str(sd.query_devices())


def find_input_device(name: str | None) -> int | None:
    """Return the index of the first input device whose name contains `name`.

    Returns None (the system default) if no name is given. Raises ValueError if a name
    is given and nothing matches, so a missing webcam is reported instead of silently
    recording from the wrong mic.
    """
    if not name:
        return None
    for index, device in enumerate(sd.query_devices()):
        if device["max_input_channels"] > 0 and name.lower() in device["name"].lower():
            log.info("Using input device %d: %s", index, device["name"])
            return index
    raise ValueError(
        f"No input device matching {name!r}. Available devices:\n{list_devices()}"
    )
