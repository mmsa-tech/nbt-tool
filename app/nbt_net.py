# SPDX-License-Identifier: GPL-3.0-only
"""
ENET gateway discovery over ALL network adapters.

The 0.5 engine sent one broadcast to 255.255.255.255 from a socket bound to 0.0.0.0. Windows sends such a
limited broadcast only through one adapter (usually the one with the default route: Wi-Fi/LAN), so a ZGW on a
separate ENET adapter (169.254.x.x) never saw it. Here every IPv4 adapter gets its own socket, and each sends
both the limited broadcast and its subnet broadcast (e.g. 169.254.255.255). Same packet as the engine
(HSFZ vehicle identification request, control 0x11, UDP 6811), same validation of the reply.
"""
import ipaddress
import select
import socket
import struct
import sys
import time

DISCOVERY_PORT = 6811
REQUEST = struct.pack(">IH", 0, 0x11)


def _windows_addresses():
    import ctypes
    from ctypes import wintypes

    class MIB_IPADDRROW(ctypes.Structure):
        _fields_ = [("dwAddr", wintypes.DWORD), ("dwIndex", wintypes.DWORD), ("dwMask", wintypes.DWORD),
                    ("dwBCastAddr", wintypes.DWORD), ("dwReasmSize", wintypes.DWORD),
                    ("unused1", ctypes.c_ushort), ("wType", ctypes.c_ushort)]

    get_table = ctypes.windll.iphlpapi.GetIpAddrTable
    size = wintypes.ULONG(0)
    get_table(None, ctypes.byref(size), False)
    buffer = ctypes.create_string_buffer(size.value + 1024)
    size = wintypes.ULONG(len(buffer))
    if get_table(buffer, ctypes.byref(size), False) != 0:
        return []
    count = wintypes.DWORD.from_buffer(buffer).value
    rows = (MIB_IPADDRROW * count).from_buffer(buffer, ctypes.sizeof(wintypes.DWORD))
    result = []
    for row in rows:
        if row.wType & 0x08:      # MIB_IPADDR_DISCONNECTED
            continue
        address = socket.inet_ntoa(struct.pack("<I", row.dwAddr))
        mask = socket.inet_ntoa(struct.pack("<I", row.dwMask))
        result.append((address, mask))
    return result


def local_ipv4():
    """[(address, netmask)] of every usable local IPv4 address, loopback excluded."""
    found = []
    if sys.platform == "win32":
        try:
            found = _windows_addresses()
        except Exception:
            found = []
    if not found:
        names = set()
        for name in (socket.gethostname(), ""):
            try:
                names.update(info[4][0] for info in socket.getaddrinfo(name or None, None, socket.AF_INET))
            except OSError:
                pass
        found = [(address, "255.255.0.0" if address.startswith("169.254.") else "255.255.255.0")
                 for address in names]
    unique = []
    for address, mask in found:
        if address.startswith(("127.", "0.")) or any(address == known for known, _ in unique):
            continue
        unique.append((address, mask))
    return unique


def _broadcast(address, mask):
    try:
        return str(ipaddress.IPv4Network("%s/%s" % (address, mask), strict=False).broadcast_address)
    except ValueError:
        return None


def discover_gateways(local_ip=None, timeout=2.0):
    adapters = [(local_ip, "255.255.0.0" if local_ip.startswith("169.254.") else "255.255.255.0")] if local_ip \
        else local_ipv4()
    print("Discovery: adapters %s" % (", ".join("%s/%s" % pair for pair in adapters) or "none"), flush=True)
    sockets = {}
    for address, mask in adapters:
        udp = None
        try:
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            udp.bind((address, 0))
        except OSError as exc:
            if udp is not None:
                udp.close()
            print("Discovery: %s skipped (%s)" % (address, exc), flush=True)
            continue
        targets = ["255.255.255.255"]
        directed = _broadcast(address, mask)
        if directed and directed not in targets:
            targets.append(directed)
        for target in targets:
            try:
                udp.sendto(REQUEST, (target, DISCOVERY_PORT))
            except OSError as exc:
                if getattr(exc, "winerror", None) != 10022:       # a VPN adapter without broadcasts: nothing wrong
                    print("Discovery: %s -> %s failed (%s)" % (address, target, exc), flush=True)
        sockets[udp] = address
    found = {}
    deadline = time.monotonic() + timeout
    try:
        while sockets and time.monotonic() < deadline:
            ready, _, _ = select.select(list(sockets), [], [], max(0.01, deadline - time.monotonic()))
            for udp in ready:
                try:
                    data, peer = udp.recvfrom(4096)
                except OSError:
                    continue
                if len(data) < 6:
                    continue
                length, control = struct.unpack(">IH", data[:6])
                if control == 0x11 and length == len(data) - 6 and b"BMWVIN" in data[6:]:
                    if peer[0] not in found:
                        found[peer[0]] = sockets[udp]
                        print("Discovery: ZGW %s answered via adapter %s" % (peer[0], sockets[udp]), flush=True)
    finally:
        for udp in sockets:
            udp.close()
    if not found:
        print("Discovery: no ZGW answered on any adapter", flush=True)
    return sorted(found)


def install(engine_module):
    """Replace the engine's single-adapter discovery with the all-adapter one."""
    engine_module.discover_gateways = discover_gateways
