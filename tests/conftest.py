import socket

import pytest


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    def blocked(*args, **kwargs):
        raise AssertionError("الشبكة معطلة / Network disabled")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setenv("HOME", str(tmp_path))
