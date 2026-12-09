import ipaddress
import json
import socket
from pathlib import Path

import pytest

TESTDATA = Path(__file__).resolve().parents[2] / "testdata"


def load_cases():
    return [json.loads(p.read_text()) for p in sorted(TESTDATA.glob("*.json"))]


CASES = load_cases()


@pytest.fixture(params=CASES, ids=lambda c: c["name"])
def case(request):
    """Every shared case in testdata/."""
    return request.param


@pytest.fixture(params=[c for c in CASES if "prototype" in c], ids=lambda c: c["name"])
def prototype_case(request):
    """The shared cases that record a result for the old prototype solver."""
    return request.param


@pytest.fixture(params=[c for c in CASES if "truth" in c], ids=lambda c: c["name"])
def synthetic_case(request):
    """The synthetic shared cases, whose true release position is known."""
    return request.param


@pytest.fixture
def no_network(monkeypatch):
    """
    Refuse any connection to another machine, and any host-name lookup, as
    if there were no internet (at sea). Local channels still work: socket
    pairs and connections to this computer itself, which libraries use
    internally (for example asyncio's event loop).
    """

    def is_local(address):
        if isinstance(address, (str, bytes)):  # a Unix socket path
            return True
        host = address[0]
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:  # a host name, not an address
            return host == "localhost"

    def refuse(what):
        raise OSError(f"network access attempted while offline: {what}")

    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex
    real_getaddrinfo = socket.getaddrinfo

    def connect(self, address):
        if not is_local(address):
            refuse(address)
        return real_connect(self, address)

    def connect_ex(self, address):
        if not is_local(address):
            refuse(address)
        return real_connect_ex(self, address)

    def getaddrinfo(host, *args, **kwargs):
        if host is not None and not is_local((host,)):
            refuse(host)
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
