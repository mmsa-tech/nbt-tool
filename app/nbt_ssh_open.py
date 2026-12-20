# SPDX-License-Identifier: GPL-3.0-only
"""Original HU_NBT SSH diagnostic client; Python 3.8+, standard library only.

Default: identify/read IP/probe SSH without requesting diagnostic unlock.
--open: one attempt at FD2E/FD2F/FDAC, then verify an SSH banner on TCP 22.
--close --state-file: restore a recorded debug-off state and verify TCP22 refusal.
Original state is saved before opening, bound to VIN, full SVK and HU address.
Protocol provenance/limitations: ../runtime/NBT_SSH_OPEN_RU.txt.
This client has only been tested against local simulators, not a physical HU.
"""

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import logging
import math
import os
from pathlib import Path
import re
import socket
import struct
import sys
import time
import uuid

TESTER = 0xF4
HU = 0x63
MAX_FRAME = 1048576
NBT_BTLD = 0x00001275
LOG = logging.getLogger("nbt_ssh")

NBT_EXPONENT = int(
    "998856008382ba602b6ca489a9d0778763472ed4924588b9cf551e80642c318e"
    "25833855b6f428d52056176617cbcfd522767d8acdf3e25c0e1ec51eabcffb31"
    "029dfae39af27f6f0dc26ada6cc870aa553c08c09d4e5cfc8d41cab301cca28a"
    "b1a31264e25160071bf038a921ee53599a5bf763dcad2f779809e8db6d2ed8eb",
    16,
)
NBT_MODULUS = int(
    "e64c8100c54417904122f6ce7eb8b34b14eac63edb684d16b6ffadc096424a55"
    "3844d480926e3d3fb081231923b1b7bfb3b1bc5034edd38a152e27ae01b7f8cb"
    "698f4b1452c247f6722ebcfa2a893294ae4ff2beb2258e9f97ba70b23f472447"
    "fec8233c76494f75dff577a3112f02d5a64bf7a08e9d1e1e4087f880cd835173",
    16,
)

SVK_TYPES = {
    0x01: "HWEL",
    0x02: "HWAP",
    0x03: "HWFR",
    0x04: "GWTB",
    0x05: "CAFD",
    0x06: "BTLD",
    0x07: "FLSL",
    0x08: "SWFL",
    0x09: "SWFF",
    0x0D: "SWFK",
}

NRC_NAMES = {
    0x10: "general reject",
    0x11: "service not supported",
    0x12: "subfunction not supported",
    0x13: "incorrect length/format",
    0x21: "busy; no automatic retry",
    0x22: "conditions not correct",
    0x24: "request sequence error",
    0x31: "request out of range",
    0x33: "security access denied",
    0x35: "invalid key",
    0x36: "attempt limit exceeded",
    0x37: "required delay not expired",
    0x78: "response pending",
    0x7E: "subfunction not supported in session",
    0x7F: "service not supported in session",
}


class NbtError(Exception):
    """A diagnostic/protocol/verification failure: never report success."""


class UdsNegative(NbtError):
    def __init__(self, service, code):
        self.service, self.code = service, code
        super().__init__(
            "NBT rejected service %02X: NRC %02X (%s)"
            % (service, code, NRC_NAMES.get(code, "unknown"))
        )


def ipv4(text):
    address = ipaddress.IPv4Address(text)
    if address.is_unspecified or address.is_multicast or str(address) == "255.255.255.255":
        raise ValueError("A unicast IPv4 address is required: %s" % text)
    return str(address)


def frame(control, body=b""):
    return struct.pack(">IH", len(body), control) + body


def recv_exact(sock, length, deadline):
    data = bytearray()
    while len(data) < length:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise NbtError("Diagnostic response timeout (including partial frame)")
        sock.settimeout(remaining)
        try:
            chunk = sock.recv(length - len(data))
        except socket.timeout as exc:
            raise NbtError("Diagnostic response timeout (including partial frame)") from exc
        if not chunk:
            raise NbtError("Gateway closed the connection before a complete response")
        data.extend(chunk)
    return bytes(data)


class HsfzClient:
    """One outstanding UDS request; absolute bounded deadlines, no retries."""

    def __init__(
        self, host, port=6801, timeout=10.0, pending_timeout=30.0, local_ip=None, sock=None
    ):
        self.timeout = timeout
        self.pending_timeout = max(timeout, pending_timeout)
        self.sock = sock
        self.host, self.port, self.local_ip = host, port, local_ip
        self.usable = True

    def __enter__(self):
        if self.sock is None:
            source = (self.local_ip, 0) if self.local_ip else None
            self.sock = socket.create_connection((self.host, self.port), self.timeout, source)
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return self

    def __exit__(self, *args):
        if self.sock is not None:
            self.sock.close()

    def request(self, payload, expected):
        if not self.usable:
            raise NbtError("Diagnostic connection is unusable after a failed request")
        if not payload or not expected:
            raise ValueError("Request and expected UDS prefix are required")
        try:
            return self._request(payload, expected)
        except (NbtError, OSError):
            self.usable = False
            raise

    def _request(self, payload, expected):
        started = time.monotonic()
        deadline = started + self.timeout
        pending_deadline = started + self.pending_timeout
        visible = (
            payload[:8].hex(" ") + " [128-byte response omitted]"
            if payload.startswith(bytes.fromhex("31 01 FD 2F"))
            else payload.hex(" ")
        )
        LOG.info("UDS TX %s", visible)
        self.sock.settimeout(self.timeout)
        self.sock.sendall(frame(0x0001, bytes((TESTER, HU)) + payload))
        while True:
            length, control = struct.unpack(">IH", recv_exact(self.sock, 6, deadline))
            if length > MAX_FRAME:
                raise NbtError("Oversized HSFZ frame: %d" % length)
            body = recv_exact(self.sock, length, deadline)
            if 0x0040 <= control <= 0x00FF:
                raise NbtError("Gateway HSFZ error %04X: %s" % (control, body.hex(" ")))
            if control == 0x0002:
                if len(body) < 2:
                    raise NbtError("Malformed HSFZ ACK")
                continue
            if control != 0x0001:
                raise NbtError("Unexpected HSFZ control %04X; stopping" % control)
            if len(body) < 3:
                raise NbtError("Truncated diagnostic HSFZ response")
            source, target = body[:2]
            if (source, target) != (HU, TESTER):
                LOG.debug("Ignoring frame from %02X to %02X", source, target)
                continue
            response = body[2:]
            LOG.info("UDS RX %s", response.hex(" "))
            if response[0] == 0x7F:
                if len(response) != 3 or response[1] != payload[0]:
                    raise NbtError("Malformed/mismatched UDS negative response")
                if response[2] == 0x78:
                    deadline = pending_deadline
                    continue
                raise UdsNegative(response[1], response[2])
            if not response.startswith(expected):
                raise NbtError(
                    f"Unexpected UDS response {response.hex(' ')!s}; expected prefix {expected.hex(' ')!s}"
                )
            return response


@dataclass(frozen=True)
class SoftwareEntry:
    kind: int
    number: int
    version: tuple

    def __str__(self):
        return "%s_%08X_%03d_%03d_%03d" % (
            SVK_TYPES.get(self.kind, "TYPE_%02X" % self.kind),
            self.number,
            *self.version,
        )


def parse_svk(response):
    """F101: seven-byte SVK header, optional padding, count * eight-byte records.

    Decode the advertised record count, not an arbitrary search for 00001275.
    Layout reference: Scapy BMW SVK definition (see accompanying notes).
    """
    if not response.startswith(bytes.fromhex("62 F1 01")):
        raise NbtError("Identification DID is not F101")
    body = response[3:]
    if len(body) < 7:
        raise NbtError("Truncated SVK header")
    count = int.from_bytes(body[2:4], "big")
    if not (1 <= count <= 512) or len(body) < 7 + count * 8:
        raise NbtError("Invalid SVK entry count/length: %d / %d" % (count, len(body)))
    start = len(body) - count * 8
    if start - 7 > 64:
        raise NbtError("Unrecognized SVK header/padding length")
    entries = []
    for offset in range(start, len(body), 8):
        item = body[offset : offset + 8]
        entries.append(
            SoftwareEntry(
                item[0],
                int.from_bytes(item[1:5], "big"),
                tuple(item[5:8]),
            )
        )
    btld = [e for e in entries if e.kind == 0x06]
    if len(btld) != 1 or btld[0].number != NBT_BTLD:
        raise NbtError(
            "Only original NBT BTLD 00001275 is supported; received: %s"
            % (", ".join(map(str, btld)) or "no BTLD")
        )
    if not any(e.kind == 0x01 for e in entries):
        raise NbtError("SVK has no HWEL record; cannot identify the HU reliably")
    return tuple(entries)


def identify(client):
    entries = parse_svk(client.request(bytes.fromhex("22 F1 01"), bytes.fromhex("62 F1 01")))
    for item in entries:
        LOG.info("HU %s", item)
    return entries


def read_hu_ip(client):
    response = client.request(bytes.fromhex("22 17 2A"), bytes.fromhex("62 17 2A"))
    if len(response) < 8 or response[3] != 0:
        raise NbtError("Unrecognized HU IP configuration response: %s" % response.hex(" "))
    try:
        return ipv4(str(ipaddress.IPv4Address(response[4:8])))
    except ValueError as exc:
        raise NbtError("HU returned an invalid IPv4 address") from exc


def calculate_response(seed):
    if len(seed) != 8:
        raise NbtError("The NBT challenge must contain exactly eight seed bytes")
    message = bytes.fromhex("FF FF FF FF 00 00 12 75") + seed
    digest = hashlib.md5(message).digest()
    number = pow(int.from_bytes(digest, "little"), NBT_EXPONENT, NBT_MODULUS)
    result = number.to_bytes(128, "big")
    return b"".join(result[i : i + 4] for i in range(124, -1, -4))


def parse_challenge(response):
    prefix = bytes.fromhex("71 01 FD 2E")
    if not response.startswith(prefix) or len(response) != len(prefix) + 8:
        raise NbtError(
            "Unknown FD2E challenge layout; need exactly 71 01 FD 2E + 8 seed bytes. "
            "No security response was sent. Save this response for analysis: "
            + response.hex(" ")
        )
    return response[4:]


def validate_routine_completion(response, routine):
    prefix = bytes.fromhex("71 01") + routine.to_bytes(2, "big")
    if response != prefix:
        raise NbtError(
            "Unknown FD%02X routine status record; no success assumed: %s"
            % (routine & 0xFF, response.hex(" "))
        )


def open_diagnostic_ssh(client, expected_identity):
    for _ in range(2):
        if identify(client) != expected_identity:
            raise NbtError("HU identity/software changed; diagnostic unlock was not started")
    session = client.request(bytes.fromhex("10 03"), bytes.fromhex("50 03"))
    if len(session) not in (2, 6):
        raise NbtError("Unrecognized extended-session response")
    challenge = client.request(
        bytes.fromhex("31 01 FD 2E FF FF FF FF"), bytes.fromhex("71 01 FD 2E")
    )
    seed = parse_challenge(challenge)
    response = calculate_response(seed)
    accepted = client.request(
        bytes.fromhex("31 01 FD 2F 00 00 00 20") + response, bytes.fromhex("71 01 FD 2F")
    )
    validate_routine_completion(accepted, 0xFD2F)
    opened = client.request(bytes.fromhex("31 01 FD AC"), bytes.fromhex("71 01 FD AC"))
    validate_routine_completion(opened, 0xFDAC)
    LOG.info("FDAC returned a positive UDS response. SSH verification is still required.")


def state_directory():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NBT_SSH_GUI" / "states"


def new_state_path():
    return (
        state_directory()
        / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex + ".json")
    )


def save_state(path, record):
    """Replace atomically; failure stops the operation before a mutation."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def load_state(path):
    try:
        record = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NbtError("Cannot read original-state record: %s" % exc) from exc
    if (
        not isinstance(record, dict)
        or record.get("schema") != "nbt-ssh-state-v1"
        or record.get("debug_initial") != 0
        or record.get("ssh_tcp_initial") != "refused"
        or record.get("phase") not in ("opening", "opened", "closing", "closed")
        or not isinstance(record.get("identity"), list)
        or not all(isinstance(item, str) for item in record["identity"])
        or not re.fullmatch("[A-HJ-NPR-Z0-9]{17}", str(record.get("vin", "")))
    ):
        raise NbtError("No eligible original-state record from this application; rollback blocked")
    return record


def read_vin(client):
    response = client.request(bytes.fromhex("22 F1 90"), bytes.fromhex("62 F1 90"))
    if not re.fullmatch(b"[A-HJ-NPR-Z0-9]{17}", response[3:]):
        raise NbtError("Unknown VIN response; cannot bind the saved state to this vehicle")
    return response[3:].decode("ascii")


def read_debug_state(client):
    response = client.request(bytes.fromhex("31 03 A0 B0"), bytes.fromhex("71 03 A0 B0"))
    if len(response) != 5 or response[4] not in (0x00, 0x01, 0xFF):
        raise NbtError("Unknown debug-package state response: " + response.hex(" "))
    return response[4]


def tcp_state(host, timeout=3.0, local_ip=None, port=22):
    """Only an explicit refusal proves no listener. Timeout/routing failure is unknown."""
    source = (local_ip, 0) if local_ip else None
    try:
        with socket.create_connection((host, port), timeout, source):
            return "open"
    except ConnectionRefusedError:
        return "refused"
    except OSError as exc:
        LOG.info("TCP %s:%d state unknown: %s", host, port, exc)
        return "unknown"


def verify_closed(client, identity, vin, host, wait, timeout, local_ip):
    deadline = time.monotonic() + wait
    while True:
        debug = read_debug_state(client)
        remaining = max(0.01, deadline - time.monotonic())
        port = tcp_state(host, min(3.0, timeout, remaining), local_ip)
        LOG.info("Close verification: debug=%02X, TCP22=%s", debug, port)
        if debug == 0 and port == "refused":
            if (
                identify(client) != identity
                or read_vin(client) != vin
                or read_hu_ip(client) != host
            ):
                raise NbtError("HU identity/address changed during close verification")
            if read_debug_state(client) == 0:
                return
        if time.monotonic() >= deadline:
            raise NbtError(
                "Close NOT verified: require debug=00, TCP22 refusal and live matching HU"
            )
        time.sleep(min(0.5, max(0, deadline - time.monotonic())))


def close_saved_state(client, record, path, identity, vin, host, args, result):
    if (
        record["identity"] != list(map(str, identity))
        or record["vin"] != vin
        or record.get("hu_ip") != host
    ):
        raise NbtError("Saved VIN/software/HU address does not match; no close command sent")
    current = read_debug_state(client)
    if current == 0xFF:
        raise NbtError("Debug state is undefined; no close command sent")
    if record["phase"] == "closed" and current != 0:
        raise NbtError(
            "This record was already restored; a later activation is not owned by this operation"
        )
    if current == 1:
        record["phase"] = "closing"
        save_state(path, record)
        session = client.request(bytes.fromhex("10 03"), bytes.fromhex("50 03"))
        if len(session) not in (2, 6):
            raise NbtError("Unrecognized extended-session response")
        result["close_sequence_started"] = True
        client.request(bytes.fromhex("31 01 A0 B0"), bytes.fromhex("71 01 A0 B0"))
    verify_closed(client, identity, vin, host, args.wait, args.timeout, args.local_ip)
    record.update(phase="closed", closed_utc=datetime.now(timezone.utc).isoformat())
    save_state(path, record)
    result.update(success=True, ssh_closed_verified=True, debug_after=0, uds_complete=True)
    LOG.info("VERIFIED: original debug-off state restored, TCP22 refused; matching HU is alive")


def probe_ssh(host, port=22, timeout=3.0, local_ip=None):
    """Read server identification only: no password, authentication or commands."""
    deadline = time.monotonic() + timeout
    source = (local_ip, 0) if local_ip else None
    try:
        with socket.create_connection((host, port), timeout, source) as sock:
            data = bytearray()
            for _ in range(50):
                line = bytearray()
                while not line.endswith(b"\n"):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise NbtError("TCP is reachable but SSH identification timed out")
                    sock.settimeout(remaining)
                    chunk = sock.recv(1)
                    if not chunk:
                        raise NbtError("TCP is reachable but peer closed without an SSH banner")
                    line.extend(chunk)
                    data.extend(chunk)
                    if len(line) > 255 or len(data) > 8192:
                        raise NbtError("Invalid or oversized SSH identification")
                if line.startswith(b"SSH-"):
                    clean = bytes(line).rstrip(b"\r\n")
                    if not re.fullmatch(b"SSH-(?:2\\.0|1\\.99)-[!-~]+(?: [ -~]*)?", clean):
                        raise NbtError("TCP is reachable but SSH identification is invalid")
                    return clean.decode("ascii")
            raise NbtError("TCP is reachable but no SSH banner followed pre-identification lines")
    except OSError as exc:
        raise NbtError("SSH %s:%d unavailable: %s" % (host, port, exc)) from exc


def wait_for_ssh(host, wait=30.0, timeout=3.0, local_ip=None, port=22):
    deadline = time.monotonic() + wait
    last = "no attempt"
    while True:
        try:
            return probe_ssh(
                host, port, min(timeout, max(0.01, deadline - time.monotonic())), local_ip
            )
        except NbtError as exc:
            last = str(exc)
        if time.monotonic() >= deadline:
            raise NbtError("SSH verification failed after %.1f s: %s" % (wait, last))
        time.sleep(min(0.5, max(0, deadline - time.monotonic())))


def discover_gateways(local_ip=None, timeout=2.0):
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        udp.bind((local_ip or "0.0.0.0", 0))
        udp.sendto(frame(0x0011), ("255.255.255.255", 6811))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            udp.settimeout(max(0.01, deadline - time.monotonic()))
            try:
                data, peer = udp.recvfrom(4096)
            except socket.timeout:
                break
            if len(data) < 6:
                continue
            length, control = struct.unpack(">IH", data[:6])
            if control == 0x0011 and length == len(data) - 6 and b"BMWVIN" in data[6:]:
                found.add(ipv4(peer[0]))
    return sorted(found)


def positive_float(text):
    value = float(text)
    if not math.isfinite(value) or not (0 < value <= 300):
        raise argparse.ArgumentTypeError("Use a finite number in (0, 300]")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--open", action="store_true", help="Request diagnostic SSH opening once")
    action.add_argument(
        "--close", action="store_true", help="Restore this application's saved debug-off state"
    )
    action.add_argument(
        "--check", action="store_true", help="Identify/read IP/probe only (default)"
    )
    action.add_argument("--discover", action="store_true", help="List ENET gateways only")
    action.add_argument(
        "--probe-only", action="store_true", help="Only check --hu-ip:22; no diagnostics"
    )
    parser.add_argument(
        "--gateway", help="ZGW IPv4, not the HU SSH address; autodetect if omitted"
    )
    parser.add_argument("--hu-ip", help="Explicit HU IPv4; otherwise read DID 172A")
    parser.add_argument(
        "--local-ip", help="Bind to this PC's ENET IPv4 for discovery, UDS and SSH"
    )
    parser.add_argument(
        "--expect-btld", help="Optional full BTLD, e.g. BTLD_00001275_003_013_001"
    )
    parser.add_argument(
        "--timeout", type=positive_float, default=10.0, help="Initial UDS deadline in seconds"
    )
    parser.add_argument(
        "--pending-timeout", type=positive_float, default=30.0, help="Absolute pending deadline"
    )
    parser.add_argument(
        "--wait", type=positive_float, default=30.0, help="Wait for SSH after FDAC, seconds"
    )
    parser.add_argument("--log", type=Path, help="Additional UTF-8 text log")
    parser.add_argument("--json", type=Path, help="Write result (including failures) as JSON")
    parser.add_argument(
        "--state-file", type=Path, help="Durable original-state JSON; required for --close"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", force=True)
    result = {
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "success": False,
        "action": "close" if args.close else "open" if args.open else "check",
        "uds_complete": False,
        "ssh_banner_verified": False,
        "root_login_verified": False,
        "ssh_closed_verified": False,
        "close_sequence_started": False,
        "open_sequence_started": False,
        "implementation_validated_on_physical_hu": False,
        "supported_nbt": False,
        "btld_number": None,
        "btld_full": None,
    }
    handler = None
    try:
        if args.log:
            handler = logging.FileHandler(args.log, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
            LOG.addHandler(handler)
        for name in ("gateway", "hu_ip", "local_ip"):
            if getattr(args, name):
                setattr(args, name, ipv4(getattr(args, name)))
        if args.pending_timeout < args.timeout:
            raise NbtError("--pending-timeout must be >= --timeout")
        saved = None
        if args.close:
            if not args.state_file:
                raise NbtError("--close requires --state-file; no original state means no rollback")
            saved = load_state(args.state_file)
            result["state_file"] = str(args.state_file.resolve())
        LOG.info("Original NBT only. This implementation has not been validated on a physical HU.")
        if args.probe_only:
            if not args.hu_ip:
                raise NbtError("--probe-only requires --hu-ip")
            host = args.hu_ip
        else:
            gateway = args.gateway
            if args.discover or not gateway:
                gateways = discover_gateways(args.local_ip)
                result["gateways"] = gateways
                for address in gateways:
                    LOG.info("ENET gateway: %s", address)
                if args.discover:
                    result.update(success=bool(gateways), action="discover")
                    return 0 if gateways else 3
                if len(gateways) != 1:
                    raise NbtError(
                        "Expected one gateway, found %d. Specify --gateway and, if needed, --local-ip. No unlock was attempted."
                        % len(gateways)
                    )
                gateway = gateways[0]
            result["gateway"] = gateway
            with HsfzClient(
                gateway, timeout=args.timeout, pending_timeout=args.pending_timeout,
                local_ip=args.local_ip,
            ) as client:
                identity = identify(client)
                result["identity"] = list(map(str, identity))
                btld = next(str(e) for e in identity if e.kind == 0x06)
                result.update(supported_nbt=True, btld_number="00001275", btld_full=btld)
                LOG.info("MANDATORY BTLD CHECK PASSED: %s (original NBT only)", btld)
                if args.expect_btld and args.expect_btld.upper() != btld:
                    raise NbtError("Full BTLD does not match --expect-btld: " + btld)
                reported_host = (
                    read_hu_ip(client) if (args.open or args.close or not args.hu_ip) else None
                )
                if (args.open or args.close) and args.hu_ip and args.hu_ip != reported_host:
                    raise NbtError("Explicit HU IP differs from DID 172A; mutation blocked")
                host = reported_host or args.hu_ip
                result["hu_ip"] = host
                LOG.info("HU IP for SSH verification: %s", host)
                if args.close:
                    vin = read_vin(client)
                    result["vin"] = vin
                    close_saved_state(
                        client, saved, args.state_file, identity, vin, host, args, result
                    )
                    return 0
                try:
                    banner = probe_ssh(
                        host, timeout=min(3.0, args.timeout), local_ip=args.local_ip
                    )
                except NbtError as exc:
                    LOG.info("Initial SSH check: %s", exc)
                else:
                    result.update(
                        success=True, ssh_banner_verified=True, banner=banner, already_open=True
                    )
                    LOG.info("SSH already responds on %s:22: %s. No unlock commands sent.", host, banner)
                    return 0
                if not args.open:
                    LOG.info(
                        "CHECK complete: NBT identified; SSH banner not verified. No unlock requested."
                    )
                    return 3
                vin = read_vin(client)
                initial_debug = read_debug_state(client)
                initial_tcp = tcp_state(host, min(3.0, args.timeout), args.local_ip)
                result.update(vin=vin, debug_initial=initial_debug, ssh_tcp_initial=initial_tcp)
                if initial_debug != 0 or initial_tcp != "refused":
                    raise NbtError(
                        "Opening blocked: original debug state must be 00 and TCP22 explicitly refused; pre-existing or unknown state will not be changed"
                    )
                path = args.state_file or new_state_path()
                result["state_file"] = str(path.resolve())
                if path.exists():
                    raise NbtError("Original-state file already exists; will not overwrite it")
                saved = dict(
                    schema="nbt-ssh-state-v1",
                    created_utc=datetime.now(timezone.utc).isoformat(),
                    vin=vin,
                    identity=list(map(str, identity)),
                    gateway=gateway, hu_ip=host,
                    debug_initial=initial_debug,
                    ssh_tcp_initial=initial_tcp,
                    phase="opening",
                )
                save_state(path, saved)
                LOG.info("Original state saved BEFORE opening: %s", path)
                result["open_sequence_started"] = True
                LOG.info("Starting ONE diagnostic open sequence. No automatic security retries.")
                open_diagnostic_ssh(client, identity)
                result["uds_complete"] = True
            banner = wait_for_ssh(host, args.wait, min(3.0, args.timeout), args.local_ip)
            saved.update(phase="opened", opened_utc=datetime.now(timezone.utc).isoformat())
            save_state(path, saved)
        if args.probe_only:
            result["hu_ip"] = host
            banner = probe_ssh(host, timeout=min(3.0, args.timeout), local_ip=args.local_ip)
        result.update(success=True, ssh_banner_verified=True, banner=banner)
        LOG.info("VERIFIED: %s:22 returned %s. Root login has NOT been tested.", host, banner)
        return 0
    except (NbtError, OSError, ValueError) as exc:
        result["error"] = str(exc)
        LOG.error("STOP: %s", exc)
        if result["open_sequence_started"] or result["close_sequence_started"]:
            LOG.error("Diagnostic state may have changed. Do not repeat blindly; save this log.")
        return 2
    except KeyboardInterrupt:
        result["error"] = "Interrupted; diagnostic state may be changed"
        LOG.error("Interrupted. No rollback/reset was sent.")
        return 130
    finally:
        if args.json:
            try:
                args.json.write_text(
                    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
            except OSError as exc:
                LOG.error("Cannot save JSON result: %s", exc)
        if handler is not None:
            LOG.removeHandler(handler)
            handler.close()


if __name__ == "__main__":
    sys.exit(main())
