import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def private_config(tmp_path, monkeypatch):
    """Tests never touch the settings of the person who runs them."""
    monkeypatch.setenv("KARTENBOGEN_CONFIG", str(tmp_path / "config.json"))


@pytest.fixture(autouse=True)
def no_error_dialogs(monkeypatch):
    """An error dialog would wait forever for a click."""

    def fail(_parent, text):
        raise AssertionError(text)

    for module in ("sheet_page", "crop_page", "main_window", "dialogs"):
        monkeypatch.setattr(f"kartenbogen.ui.{module}.show_error", fail)


@pytest.fixture(scope="session")
def qapp():
    from kartenbogen.__main__ import create_app

    return create_app(["test"])
