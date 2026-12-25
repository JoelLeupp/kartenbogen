import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def private_config(tmp_path, monkeypatch):
    """Tests never touch the settings of the person who runs them."""
    monkeypatch.setenv("KARTENBOGEN_CONFIG", str(tmp_path / "config.json"))


@pytest.fixture(scope="session")
def qapp():
    from kartenbogen.__main__ import create_app

    return create_app(["test"])
