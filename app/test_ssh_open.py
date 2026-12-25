# SPDX-License-Identifier: GPL-3.0-only
"""SSH tab without a car:  .venv\\Scripts\\python.exe -B test_ssh_open.py

The real window and the real worker process against a fake ZGW + NBT on 127.0.0.1:6801; port 22 on 127.0.0.1
opens only after the right unlock. Checks what each button asks the NBT, how often, and that nothing is sent
twice. Only the UDP search is skipped: the window gets the gateway address as if it had been found."""
import socket
import struct
import sys
import threading
import time

import nbt_ssh_open as engine
import nbt_tool

FAILED, REQUESTS, KNOCKS = [], [], []
SEED = bytes(range(1, 9))
NBT = {"ssh": None, "btld": 0x1275, "reject": False}
nbt_tool.messagebox.showerror = lambda *a, **k: REQUESTS.append("dialog")
nbt_tool.messagebox.showinfo = lambda *a, **k: REQUESTS.append("dialog")


def check(name, good):
    print(("PASS " if good else "FAIL ") + name)
    if not good:
        FAILED.append(name)


def open_port_22():
    server = socket.socket()
    server.bind(("127.0.0.1", 22))
    server.listen(5)
    NBT["ssh"] = server

    def serve():
        while True:
            try:
                client, _ = server.accept()
            except OSError:
                return
            KNOCKS.append(1)
            client.sendall(b"SSH-2.0-OpenSSH_5.9 QNX_Secure_Shell-20120127\r\n")
            client.close()
    threading.Thread(target=serve, daemon=True).start()


def close_port_22():
    if NBT["ssh"]:
        NBT["ssh"].close()
        NBT["ssh"] = None


def answer(uds):
    if uds == bytes.fromhex("22F101"):
        records = [(1, 0x1111, (1, 2, 3)), (6, NBT["btld"], (3, 13, 1)), (8, 0x2222, (4, 5, 6))]
        return bytes.fromhex("62F101") + bytes((1, 1)) + len(records).to_bytes(2, "big") + bytes(3) + b"".join(
            bytes((k,)) + n.to_bytes(4, "big") + bytes(v) for k, n, v in records)
    if uds == bytes.fromhex("22172A"):
        return bytes.fromhex("62172A00") + socket.inet_aton("127.0.0.1")
    if uds == bytes.fromhex("1003"):
        return bytes.fromhex("5003")
    if uds == bytes.fromhex("3101FD2EFFFFFFFF"):
        return bytes.fromhex("7101FD2E") + SEED
    if uds.startswith(bytes.fromhex("3101FD2F00000020")):
        if NBT["reject"] or uds[8:] != engine.calculate_response(SEED):
            return bytes.fromhex("7F3135")
        return bytes.fromhex("7101FD2F")
    if uds == bytes.fromhex("3101FDAC"):
        open_port_22()
        return bytes.fromhex("7101FDAC")
    return bytes((0x7F, uds[0], 0x31))


def gateway():
    server = socket.socket()
    server.bind(("127.0.0.1", 6801))
    server.listen(5)
    while True:
        client, _ = server.accept()
        try:
            while True:
                head = client.recv(6, socket.MSG_WAITALL)
                if len(head) < 6:
                    break
                body = client.recv(struct.unpack(">I", head[:4])[0], socket.MSG_WAITALL)
                REQUESTS.append(body[2:6].hex().upper())
                reply = bytes((0x63, 0xF4)) + answer(body[2:])
                client.sendall(struct.pack(">IH", len(reply), 1) + reply)
        except OSError:
            pass
        client.close()


def run(app, action):
    """press a button, wait until the window is idle; -> (requests, log lines, seconds)"""
    REQUESTS.clear()
    KNOCKS.clear()
    first, began = len(app.lines), time.monotonic()
    app.start(action)
    while app.busy and time.monotonic() - began < 60:
        app.root.update()
        time.sleep(0.01)
    return list(REQUESTS), app.lines[first:], time.monotonic() - began


READ = ["22F101", "22172A"]
UNLOCK = ["1003", "3101FD2E", "3101FD2F", "3101FDAC"]

for port in (22, 6801):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            sys.exit("port %d on this PC is in use, the test cannot run" % port)
threading.Thread(target=gateway, daemon=True).start()
root = nbt_tool.ctk.CTk()
app = nbt_tool.NbtToolWindow(root, ui_language="uk")
app._later = lambda *a: None                        # no automatic follow-ups: count one button at a time
app.values["gateway"].set("127.0.0.1")
app.values["wait"].set("5")

sent, _, _ = run(app, "open")
check("open before a check: refused, nothing sent", sent == ["dialog"])

sent, log, took = run(app, "check")
print("     check %.1f s, %s" % (took, sent))
check("check: software list once, IP once", sent == READ)
check("check: one port 22 test", sum("Initial SSH check" in x for x in log) == 1)
check("check: closed, IP filled, open allowed", app.ssh_status.key == "закрито"
      and app.values["hu_ip"].get() == "127.0.0.1" and app.open_button.cget("state") == "normal")
check("check: each version is logged once", sum("BTLD_00001275" in x and "CHECK" not in x for x in log) == 1)

sent, log, took = run(app, "open")
print("     open %.1f s, %s, %d log lines" % (took, sent, len(log)))
check("open after a check: only the unlock, once, then a window", sent == UNLOCK + ["dialog"])
check("open: one banner check", len(KNOCKS) == 1)
check("open: SSH is open, button stays available", app.ssh_status.key == "відкрито"
      and app.result.get("success") is True and app.open_button.cget("state") == "normal")
check("open: no VIN, no state file", not any(k in app.result for k in ("vin", "state_file")))

sent, _, _ = run(app, "open")
check("open again: sees that SSH is open, no unlock", sent == READ + ["dialog"] and app.result.get("already_open") is True)

sent, _, _ = run(app, "probe")
check("SSH test: open, no diagnostics", sent == [] and app.ssh_status.key == "відкрито" and len(KNOCKS) == 1)
close_port_22()
sent, _, _ = run(app, "probe")
check("SSH test after NBT restart: closed", sent == [] and app.ssh_status.key == "закрито")

NBT["reject"] = True
sent, _, _ = run(app, "open")
check("rejected key: one attempt, stops, not reported as open", sent == UNLOCK[:3]
      and app.result.get("success") is False and app.ssh_status.key != "відкрито")
sent, _, _ = run(app, "open")
check("after a failure: everything is read again first", sent[:2] == READ)
NBT["reject"] = False

NBT["btld"] = 0x1FFD
sent, _, _ = run(app, "check")
check("not an NBT: open stays blocked", sent == ["22F101"] and app.open_button.cget("state") == "disabled")
sent, _, _ = run(app, "open")
check("not an NBT: nothing sent", sent == ["dialog"])

app.close()
print("%d failed" % len(FAILED))
sys.exit(1 if FAILED else 0)
