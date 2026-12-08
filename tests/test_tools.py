import pytest

from jarvis.tools import ToolError, ToolRegistry, default_registry


def test_definitions_are_strict_and_complete():
    registry = default_registry()
    assert registry.names == [
        "open_app", "list_shortcuts", "run_shortcut", "get_volume", "set_volume", "get_datetime",
    ]
    for definition in registry.definitions():
        schema = definition["input_schema"]
        assert definition["strict"] is True
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"])


def test_duplicate_names_rejected():
    registry = ToolRegistry()
    registry.tool(description="x")(lambda: "a")
    with pytest.raises(ValueError):
        registry.tool(description="x", name="<lambda>")(lambda: "b")


def test_errors_become_error_results():
    registry = ToolRegistry()

    @registry.tool(description="Fails politely.")
    def polite() -> str:
        raise ToolError("No such app.")

    @registry.tool(description="Crashes.")
    def crash() -> str:
        raise RuntimeError("boom")

    assert registry.execute("polite", {}).content == "No such app."
    assert registry.execute("polite", {}).is_error
    assert registry.execute("crash", {}).is_error
    assert registry.execute("missing", {}).is_error


def test_set_volume_clamps(monkeypatch):
    from jarvis.tools import volume

    scripts = []
    monkeypatch.setattr(volume, "osascript", lambda script: scripts.append(script) or "")
    registry = ToolRegistry()
    volume.register(registry)
    assert registry.execute("set_volume", {"level": 150}).content == "Volume set to 100%."
    assert "output volume 100" in scripts[0]


def test_open_app_passes_name_as_single_argument(monkeypatch):
    from jarvis.tools import apps

    calls = []
    monkeypatch.setattr(apps, "run", lambda args: calls.append(args) or "")
    registry = ToolRegistry()
    apps.register(registry)
    registry.execute("open_app", {"name": "Safari; rm -rf ~"})
    assert calls == [["open", "-a", "Safari; rm -rf ~"]]
