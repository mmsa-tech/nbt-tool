# SPDX-License-Identifier: GPL-3.0-only
"""Work through e.d.s://remote without a car:  .venv\\Scripts\\python.exe -B test_vpn.py

The real window and worker process. The "PC at the car" is 127.0.0.2: a relay of ports 6801 and 22 plus the
state on port 26810, which behaves like e.d.s://remote (an accepted and then dropped connection for a closed
port). The fake NBT behind it says its own address is one this PC cannot reach."""
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import time

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="nbt-vpn-test-")      # not the user's saved address
import nbt_i18n
import nbt_ssh_open as engine
import nbt_tool
import vpn_link

REMOTE, NBT_IP = "127.0.0.2", "203.0.113.9"      # the second is a documentation address: never answers
FAILED, REQUESTS, PROMPTS = [], [], []
SEED = bytes(range(1, 9))
CAR = {"ssh": "closed", "opens": True}
STATE = {"on": True, "access": "allowed", "leads_to": NBT_IP, "protocol": 1, "hsfz": True}
nbt_tool.messagebox.showerror = lambda *a, **k: PROMPTS.append(a[1])
nbt_tool.messagebox.showinfo = lambda *a, **k: PROMPTS.append(a[1])
nbt_tool.messagebox.askokcancel = lambda *a, **k: PROMPTS.append(a[1])        # None: "Cancel"


def check(name, good):
    print(("PASS " if good else "FAIL ") + name)
    if not good:
        FAILED.append(name)


def answer(uds):
    if uds == bytes.fromhex("22F101"):
        records = [(1, 0x1111, (1, 2, 3)), (6, 0x1275, (3, 13, 1))]
        return bytes.fromhex("62F101") + bytes((1, 1)) + len(records).to_bytes(2, "big") + bytes(3) + b"".join(
            bytes((k,)) + n.to_bytes(4, "big") + bytes(v) for k, n, v in records)
    if uds == bytes.fromhex("22172A"):
        return bytes.fromhex("62172A00") + socket.inet_aton(NBT_IP)
    if uds == bytes.fromhex("1003"):
        return bytes.fromhex("5003")
    if uds == bytes.fromhex("3101FD2EFFFFFFFF"):
        return bytes.fromhex("7101FD2E") + SEED
    if uds.startswith(bytes.fromhex("3101FD2F00000020")):
        return bytes.fromhex("7101FD2F" if uds[8:] == engine.calculate_response(SEED) else "7F3135")
    if uds == bytes.fromhex("3101FDAC"):
        if CAR["opens"]:
            threading.Timer(1.0, CAR.update, kwargs={"ssh": "open"}).start()      # sshd needs a moment
        return bytes.fromhex("7101FDAC")
    return bytes((0x7F, uds[0], 0x31))


def drop(client):
    client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
    client.close()


def diagnostics(client):
    while True:
        head = client.recv(6, socket.MSG_WAITALL)
        if len(head) < 6:
            return client.close()
        body = client.recv(struct.unpack(">I", head[:4])[0], socket.MSG_WAITALL)
        REQUESTS.append(body[2:6].hex().upper())
        reply = bytes((0x63, 0xF4)) + answer(body[2:])
        client.sendall(struct.pack(">IH", len(reply), 1) + reply)


def ssh(client):
    if CAR["ssh"] != "open":
        return drop(client)
    client.sendall(b"SSH-2.0-OpenSSH_5.9 QNX_Secure_Shell-20120127\r\n")
    client.close()


def info(client):
    if not STATE["on"]:
        return drop(client)
    reply = {"app": "renamed again", "protocol": STATE["protocol"], "version": "test", "access": STATE["access"]}
    if STATE["access"] == "allowed":
        reply.update(car="BMW", hsfz=STATE["hsfz"], gateway_ip="127.0.0.8", head_unit_ip=STATE["leads_to"],
                     tcp={"6801": "127.0.0.8", "22": STATE["leads_to"]}, udp={}, ssh=CAR["ssh"])
    client.sendall(json.dumps(reply).encode() + b"\n")
    client.close()


def serve(address, port, handler):
    server = socket.socket()
    server.bind((address, port))
    server.listen(5)

    def one(client):
        try:
            handler(client)
        except OSError:
            client.close()

    def loop():
        while True:
            threading.Thread(target=one, args=(server.accept()[0],), daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()


def run(app, action=None):
    """press a button (or wait for what is already running); -> (requests, log text, seconds)"""
    first, began = len(app.lines), time.monotonic()
    if action:
        REQUESTS.clear()
        app.start(action)
    while app.busy and time.monotonic() - began < 90:
        app.root.update()
        time.sleep(0.01)
    return list(REQUESTS), "\n".join(app.lines[first:]), time.monotonic() - began


def click(app, on):
    REQUESTS.clear()
    first = len(app.lines)
    app.vpn.set(on)
    app._vpn_clicked()
    run(app)
    return "\n".join(app.lines[first:])


def field(app):
    return app.values["hu_ip"].get()


READ = ["22F101", "22172A"]
UNLOCK = ["1003", "3101FD2E", "3101FD2F", "3101FDAC"]
serve(REMOTE, 6801, diagnostics)
serve(REMOTE, 22, ssh)
serve(REMOTE, vpn_link.INFO_PORT, info)
root = nbt_tool.ctk.CTk()
app = nbt_tool.NbtToolWindow(root, ui_language="uk")
app._later = lambda *a: None                        # no automatic follow-ups: count one button at a time
app.values["wait"].set("6")

# --- detection by itself
app.values["gateway"].set(REMOTE)
sent, log, took = run(app, "check")
print("     check %.1f s" % took)
check("the car on another PC is noticed, the box ticks itself", app.vpn.get() and "увімкнено" in log)
check("IP NBT holds the VPN address, all tabs use it", field(app) == REMOTE and app.fix["host"].get() == REMOTE)
check("the real address is shown", NBT_IP in app.vpn_note.get())
check("the badge is on top", REMOTE in app.vpn_banner.get() and app.vpn_badge.winfo_manager() == "pack")
check("a closed port is 'closed', not 'no answer'", app.ssh_status.key == "закрито" and "Можна натиснути" in log)
check("read once", sent == READ)
check("the field cannot be edited over VPN", app.hu_entry.cget("state") == "disabled")
check("the address is remembered", vpn_link.load_address() == REMOTE)

# --- open
sent, log, took = run(app, "open")
print("     open %.1f s, %s" % (took, sent))
check("open: unlock once, nothing read again", sent == UNLOCK)
check("open: a window says it lasts until a reboot", any("до перезавантаження" in p for p in PROMPTS))
check("open: real SSH banner through the relay", app.ssh_status.key == "відкрито" and app.result["success"] is True)
sent, _, _ = run(app, "probe")
check("SSH test: open, no diagnostics", sent == [] and app.ssh_status.key == "відкрито")
sent, _, _ = run(app, "open")
check("open again: no unlock", sent == READ and app.result.get("already_open") is True)
CAR["ssh"] = "closed"
run(app, "probe")
check("SSH test after NBT restart: closed", app.ssh_status.key == "закрито")

# --- protection
STATE["leads_to"] = "127.0.0.7"
sent, log, _ = run(app, "open")
check("the relay now leads to another head unit: nothing is unlocked", not set(sent) & set(UNLOCK))
check("... it is explained, and no tab uses that address", NBT_IP in log and field(app) == "")
sent, _, _ = run(app, "check")
check("check with another head unit: open stays blocked", app.open_button.cget("state") == "disabled")
STATE["leads_to"] = NBT_IP
run(app, "check")
check("the right head unit again: allowed", app.open_button.cget("state") == "normal" and field(app) == REMOTE)
CAR["ssh"] = "unreachable"
sent, log, _ = run(app, "open")
check("the port is not simply closed: nothing is unlocked", not set(sent) & set(UNLOCK))
_, log, _ = run(app, "check")
check("the NBT is silent: no advice to press the button", "Можна натиснути" not in log and "навіть біля машини" in log)
CAR["ssh"] = "closed"
STATE["hsfz"] = False
run(app, "check")
check("not an F-series BMW", app.result.get("vpn_error") == "no_bmw")
STATE["hsfz"] = True
real, STATE["leads_to"] = STATE["leads_to"], None
sent, log, _ = run(app, "check")
check("the head unit IP is unknown there: said what to do", app.result.get("vpn_error") == "no_ssh"
      and app.open_button.cget("state") == "disabled")
STATE["leads_to"] = real

# --- another PC, another version
STATE["access"] = "busy"
sent, log, _ = run(app, "check")
check("another PC is working: said at once, no diagnostics", sent == [] and nbt_tool.VPN_ERRORS["busy"] in log)
STATE.update(access="allowed", protocol=2)
run(app, "check")
check("another protocol: stops", app.result.get("vpn_error") == "protocol")
STATE["protocol"] = 1

# --- the box by hand
run(app, "check")
log = click(app, False)
check("unticked: the real address is back and tested, not ticked again", not app.vpn.get() and field(app) == NBT_IP
      and "постав галочку" in log and app.vpn_badge.winfo_manager() == "")
check("unticked: the field can be edited", app.hu_entry.cget("state") == "normal")
log = click(app, True)
check("ticked after the search: address and SSH test by itself", field(app) == REMOTE
      and app.ssh_status.key == "закрито")

# --- another program at the car (no e.d.s://remote)
STATE["on"] = False
app.vpn.set(False)
app.values["gateway"].set("")
app.values["gateway"].set(REMOTE)
sent, log, _ = run(app, "check")
check("diagnostics without e.d.s://remote: said plainly", sent == READ and "немає e.d.s://remote" in log)
STATE["on"] = True

# --- search
app.values["gateway"].set("")
app.vpn.set(True)
_, log, took = run(app, "discover")
check("search over VPN: the remembered address first, no broadcast (%.1f s)" % took,
      app.values["gateway"].get() == REMOTE and "Discovery" not in log)

# --- the address of e.d.s://remote typed as the NBT (what blocked 1.6.1)
app.vpn.set(False)
app.values["gateway"].set("")
app.values["gateway"].set(REMOTE)
app.values["hu_ip"].set(REMOTE)
run(app, "check")
check("the VPN address typed as IP NBT is understood", app.vpn.get() and app.real_hu_ip == NBT_IP
      and app.ssh_status.key == "закрито")

# --- large files
for start in (lambda: app.start_loc("install"), lambda: app.start_loc("revert")):
    PROMPTS.clear()
    start()
    check("large file: warned about the VPN", len(PROMPTS) == 1 and "через VPN" in PROMPTS[0])
for var in app.apps_checks.values():
    var.set(True)
PROMPTS.clear()
app.start_apps("install")
check("apps: warned about the VPN", len(PROMPTS) == 1 and "через VPN" in PROMPTS[0])

# --- cable
engine_on_cable, vpn_link.CABLE_NET = vpn_link.CABLE_NET, vpn_link.ipaddress.IPv4Network("127.0.0.0/8")
app.finish("check", 3, {"vpn": "cable", "hu_ip": NBT_IP, "ssh_port": "closed"})
check("a cable: the box is taken off, the real address is used", not app.vpn.get() and field(app) == NBT_IP)
vpn_link.CABLE_NET = engine_on_cable
PROMPTS.clear()
app.start_loc("install")
check("a cable: no VPN warning", len(PROMPTS) == 1 and "VPN" not in PROMPTS[0])

# --- the page must not jump: every button fits its text, and a colour change leaves its size alone
def buttons(widget):
    for child in widget.winfo_children():
        if isinstance(child, nbt_tool.Button):
            yield child
        yield from buttons(child)


root.update()
sizes, moved = {}, []
for b in buttons(root):
    sizes[b] = (b.winfo_width(), b.winfo_height())
    b.bind("<Configure>", lambda ev, b=b: moved.append(b) if (b.winfo_width(), b.winfo_height()) != sizes[b] else None)
for busy in (True, False, True, False):
    app._set_busy(busy)
    root.update()
check("buttons keep their size while the window is busy (%d buttons)" % len(sizes), len(sizes) > 15 and not moved)

# --- languages
texts = list(nbt_tool.VPN_ERRORS.values()) + ["Через VPN", "працює лише з e.d.s://remote", "  ПРАЦЮЮ ЧЕРЕЗ VPN · %s  "]
check("every error has an English text", all(t in nbt_i18n.EN and t.count("%s") == nbt_i18n.EN[t].count("%s")
                                             for t in texts))
app.close()
print("%d failed" % len(FAILED))
sys.exit(1 if FAILED else 0)
