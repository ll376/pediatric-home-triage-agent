"""Explicit legacy protocol fixture for stored V3 episodes with a pending screen."""

import pytest


@pytest.fixture
def resumed_v3(monkeypatch):
    from backend import main

    original = main.t.start

    def previous(*args, **kwargs):
        state = original(*args, **kwargs)
        state.pop("policy", None)
        return state

    monkeypatch.setattr(main.t, "start", previous)
