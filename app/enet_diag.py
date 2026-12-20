# SPDX-License-Identifier: GPL-3.0-only
"""
ENET diagnostics (HSFZ, TCP 6801 on the ZGW) for NBT_Tool's NBT reboot button on tab 1.
Moved unchanged out of drift_mode.py (1.3.6) when xDrive mode switched to the NBT's own MOST tunnel (1.4.0).
"""
import select
import socket
import struct
import time

from nbt_i18n import T
from mediabt_fix import FixError
import nbt_net

SRC = 0xF4                       # tester address
DIAG_PORT, IDENT_PORT = 6801, 6811


# ---- HSFZ ---------------------------------------------------------------------------------------------
class DiagError(Exception):
    pass


class LinkLost(DiagError):
    """The ENET/TCP link itself is gone: never treated as 'this ECU did not answer'."""


MAX_FRAME = 65536
PENDING_LIMIT = 30.0          # max total wait while an ECU keeps answering 7F xx 78 (response pending)


class Hsfz:
    """One TCP/6801 session to the ZGW; the target byte routes each request to an ECU."""

    def __init__(self, ip, timeout=6.0):
        self.ip = ip
        try:
            self.sock = socket.create_connection((ip, DIAG_PORT), timeout=timeout)
        except OSError as exc:
            raise FixError(T("Шлюз %s не приймає діагностику на порту %d (%s).") % (ip, DIAG_PORT, exc))
        self.sock.settimeout(1.0)
        self.buf = bytearray()

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def _frame(self, deadline):
        while True:
            if len(self.buf) >= 6:
                length, ctrl = struct.unpack(">IH", self.buf[:6])
                if length > MAX_FRAME:
                    raise LinkLost("invalid HSFZ frame length %d" % length)
                if len(self.buf) >= 6 + length:
                    body = bytes(self.buf[6:6 + length])
                    del self.buf[:6 + length]
                    return ctrl, body
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None, None
            self.sock.settimeout(min(1.0, max(0.05, remaining)))
            try:
                chunk = self.sock.recv(4096)
            except socket.timeout:
                continue
            except OSError as exc:
                raise LinkLost("connection lost (%s)" % exc)
            if not chunk:
                raise LinkLost("gateway closed the connection")
            self.buf += chunk

    def request(self, target, uds, p2=6.0):
        uds = bytes(uds)
        try:
            self.sock.sendall(struct.pack(">IH", 2 + len(uds), 1) + bytes([SRC, target]) + uds)
        except OSError as exc:
            raise LinkLost("connection lost (%s)" % exc)
        now = time.monotonic()
        deadline, hard_deadline = now + p2, now + max(p2, PENDING_LIMIT)
        positive = (uds[0] + 0x40) & 0xFF
        while True:
            ctrl, body = self._frame(min(deadline, hard_deadline))
            if ctrl is None:
                raise DiagError("no answer from 0x%02X to %s" % (target, uds.hex(" ").upper()))
            if ctrl != 1 or len(body) < 3 or body[0] != target or body[1] != SRC:
                continue                                    # ack, status or another ECU's reply
            resp = body[2:]
            if resp == uds:
                continue                                    # echo
            if len(resp) >= 3 and resp[0] == 0x7F and resp[1] == uds[0] and resp[2] == 0x78:
                deadline = min(time.monotonic() + p2, hard_deadline)   # response pending, capped
                continue
            if resp[0] != positive and not (len(resp) >= 2 and resp[0] == 0x7F and resp[1] == uds[0]):
                continue                                    # late answer to an earlier request: not ours
            return resp

    def did(self, ecu, did_):
        hi, lo = did_ >> 8, did_ & 0xFF
        r = self.request(ecu, (0x22, hi, lo))
        if len(r) < 3 or r[0] != 0x62 or r[1] != hi or r[2] != lo:
            raise DiagError("0x%02X 22 %04X -> %s" % (ecu, did_, r.hex(" ").upper()))
        return r[3:]

    def obd(self, ecu, pid):
        r = self.request(ecu, (0x01, pid))
        if len(r) < 2 or r[0] != 0x41 or r[1] != pid:
            raise DiagError("0x%02X 01 %02X -> %s" % (ecu, pid, r.hex(" ").upper()))
        return r[2:]


def discover_zgw(log, timeout=2.0):
    """HSFZ ident on every IPv4 adapter at once; returns the IP that says DIAGADR10 (the ZGW, not the NBT)."""
    sockets = []
    found = {}
    try:
        for address, mask in nbt_net.local_ipv4():
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                udp.bind((address, 0))
                udp.setblocking(False)
            except OSError:
                udp.close()
                continue
            sockets.append(udp)
            targets = {"255.255.255.255"}
            directed = nbt_net._broadcast(address, mask)
            if directed:
                targets.add(directed)
            for target in targets:
                try:
                    udp.sendto(struct.pack(">IH", 0, 0x11), (target, IDENT_PORT))
                except OSError:
                    pass
        deadline = time.monotonic() + timeout
        while sockets and time.monotonic() < deadline:
            ready, _, _ = select.select(sockets, [], [], max(0.0, min(0.2, deadline - time.monotonic())))
            for udp in ready:
                try:
                    data, peer = udp.recvfrom(4096)
                except OSError:
                    continue
                if len(data) < 6 or struct.unpack(">IH", data[:6])[1] != 0x11:
                    continue
                text = data[6:].decode("latin1", "replace")
                i = text.find("DIAGADR")
                if i >= 0:
                    found[peer[0]] = text[i + 7:i + 9]
    finally:
        for udp in sockets:
            udp.close()
    for ip, addr in sorted(found.items()):
        log(T("ENET: %s відповів, DIAGADR %s") % (ip, addr))
    zgw = [ip for ip, addr in found.items() if addr.upper() == "10"]
    if not zgw:
        raise FixError(T("Шлюз ZGW (DIAGADR 10) не знайдено. Ноут підключено ENET-кабелем, запалювання ввімкнене?"))
    return zgw[0]
