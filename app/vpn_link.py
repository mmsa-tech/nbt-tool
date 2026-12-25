# SPDX-License-Identifier: GPL-3.0-only
"""Remote work: the car hangs on another PC, and e.d.s://remote on that PC relays its ports over a VPN.

e.d.s://remote answers on TCP 26810 with one JSON line, whatever VPN or network lies between the two PCs. That
answer, not the address range, is what tells remote work from a cable. Nothing is ever sent to that port.
Standard library only: the diagnostic worker process imports this module too."""
import ipaddress
import json
import os
from pathlib import Path
import socket
import time

INFO_PORT = 26810
PROTOCOL = 1
CABLE_NET = ipaddress.IPv4Network("169.254.0.0/16")
SSH_STATES = ("open", "closed", "unreachable")


class VpnError(Exception):
    """code: busy / protocol / no_bmw / no_ssh / mismatch"""

    def __init__(self, code, text):
        self.code = code
        super().__init__(text)


def on_cable(address):
    """True for the 169.254 network that the car itself uses on the ENET cable."""
    return ipaddress.IPv4Address(address) in CABLE_NET


def read_info(address, timeout=2.0, answer_timeout=12.0, local_ip=None):
    """The state from e.d.s://remote, or None when nothing like it answers at this address."""
    source = (local_ip, 0) if local_ip else None
    data = bytearray()
    try:
        with socket.create_connection((address, INFO_PORT), timeout, source) as sock:
            deadline = time.monotonic() + answer_timeout          # it tests port 22 of the NBT first
            while b"\n" not in data and len(data) < 65536:
                left = deadline - time.monotonic()
                if left <= 0:
                    return None
                sock.settimeout(left)
                chunk = sock.recv(4096)
                if not chunk:
                    break
                data += chunk
        info = json.loads(bytes(data).split(b"\n", 1)[0].decode("utf-8"))
    except (OSError, ValueError):
        return None
    # by the shape of the answer, not by the name in it: the program has already been renamed once
    return info if isinstance(info, dict) and {"app", "protocol", "access"} <= info.keys() else None


def connect(address, local_ip=None):
    """None: no e.d.s://remote there. Otherwise its state; VpnError when it does not let this PC in."""
    info = read_info(address, local_ip=local_ip)
    if info is None:
        return None
    if info["access"] == "busy":
        raise VpnError("busy", "e.d.s://remote is busy with another PC")
    if info["protocol"] != PROTOCOL or info["access"] != "allowed":
        raise VpnError("protocol", "e.d.s://remote speaks another protocol: %s, %s" % (info["protocol"], info["access"]))
    return info


def ssh_state(info, nbt_ip=None):
    """State of port 22 behind e.d.s://remote. The relay must lead to the NBT that diagnostics has identified."""
    if info.get("hsfz") is not True:
        raise VpnError("no_bmw", "e.d.s://remote is not connected to a BMW F-series gateway")
    target = (info.get("tcp") or {}).get("22")
    if not target:
        raise VpnError("no_ssh", "e.d.s://remote does not relay port 22")
    if nbt_ip and target != nbt_ip:
        raise VpnError("mismatch", "e.d.s://remote relays port 22 to %s, but the NBT reports %s" % (target, nbt_ip))
    return info.get("ssh") if info.get("ssh") in SSH_STATES else "unreachable"


# ---- last address -------------------------------------------------------------------------------------
def address_file():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NBT_SSH_GUI" / "vpn.json"


def load_address():
    try:
        return str(ipaddress.IPv4Address(json.loads(address_file().read_text(encoding="utf-8"))["address"]))
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def save_address(address):
    try:
        path = address_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"address": address}) + "\n", encoding="utf-8")
    except OSError:
        pass                                     # only a convenience: the address can be typed again
