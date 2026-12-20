# SPDX-License-Identifier: GPL-3.0-only
"""(Linux: needs /bin/sh and test/nbt_xdrive_host) NBT_Tool's xDrive tab end to end: a real paramiko SSH server that
runs commands with /bin/sh in a temporary "NBT", the host build of nbt_xdrive with the simulated car behind it.
The NBT paths are moved into the temporary folder; the car files are the real ones from ..\\..\\xdrive, except that the
helper uploaded is the host build (the car build cannot run on Linux)."""
import os
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

TEST = Path(__file__).resolve().parent
ROOT = TEST.parent.parent
sys.path.insert(0, str(ROOT))
import paramiko
import mediabt_fix as mf
import xdrive_mode as xm

mf.ENV = ""
key = paramiko.RSAKey.generate(2048)


class Srv(paramiko.ServerInterface):
    def check_auth_password(self, u, p):
        return paramiko.AUTH_SUCCESSFUL if (u, p) == ("root", "pw") else paramiko.AUTH_FAILED

    def get_allowed_auths(self, u):
        return "password"

    def check_channel_request(self, kind, cid):
        return paramiko.OPEN_SUCCEEDED

    def check_channel_exec_request(self, ch, cmd):
        def run():
            p = subprocess.Popen(["/bin/sh", "-c", cmd.decode()], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE)

            def feed():
                while True:
                    d = ch.recv(65536)
                    if not d:
                        break
                    p.stdin.write(d)
                p.stdin.close()
            threading.Thread(target=feed, daemon=True).start()
            out, err = p.stdout.read(), p.stderr.read()
            p.wait()
            ch.sendall(out)
            ch.sendall_stderr(err)
            ch.send_exit_status(p.returncode)
            ch.close()
        threading.Thread(target=run, daemon=True).start()
        return True


lsock = socket.socket()
lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
lsock.bind(("127.0.0.1", 0))
lsock.listen(5)
port = lsock.getsockname()[1]


def accept():
    while True:
        c, _ = lsock.accept()
        t = paramiko.Transport(c)
        t.add_server_key(key)
        t.start_server(server=Srv())


threading.Thread(target=accept, daemon=True).start()

nbt = Path(tempfile.mkdtemp())
xm.PLUGINS = str(nbt / "Plugins")
xm.PLUGIN_DIR = xm.PLUGINS + "/NbtXdMode"
xm.OLD_PLUGIN_DIR = xm.PLUGINS + "/NbtDrift"
xm.TEMP_HELPER = str(nbt / "nbt_xdrive_tool")
xm.PLUGIN_LOG = str(nbt / "nbt-xdmode.log")
xm.RESTART_HMI = "echo restart >> %s/hmi_restarts" % nbt
xm.LIBS = ""
xm.time.sleep = lambda s: None
real_local = xm.XDriveMode._local
xm.XDriveMode._local = lambda self, name: ((TEST / "nbt_xdrive_host").read_bytes() if name == xm.HELPER
                                           else real_local(self, name))
(nbt / "Plugins" / "NbtDrift").mkdir(parents=True)
(nbt / "Plugins" / "NbtDrift" / "libNbtDrift.so").write_bytes(b"old")
CTX = {"ssh": {"host": "127.0.0.1", "port": str(port), "user": "root", "password": "pw"}}
FAILED = []


def op(name, want_ok, want_text, **env):
    for k in [k for k in os.environ if k.startswith("FAKE_")]:
        del os.environ[k]
    os.environ.update({k: str(v) for k, v in env.items()})
    lines = []
    r = xm.run_operation(name, CTX, lines.append)
    good = r["success"] == want_ok and want_text in r.get("message", "")
    print(("ok   " if good else "FAIL ") + "%s %s -> %s | %s" % (name, env or "", r["success"], r.get("message")))
    if not good:
        FAILED.append(name)
        print("\n".join(lines))
    return r


r = op("detect", True, "списку перевірених")
assert r["kind"] == "verified" and r["plugin"] == "absent", r
print("     car lines:", " / ".join(r["car_lines"]))
op("detect", True, "перемикання заблоковано", FAKE_DSC="0F9999")
op("detect", False, "каналу MOST", FAKE_NOTUNNEL=1)
op("rwd", True, "xDrive OFF (RWD) увімкнено")
op("rwd", False, "увімкни P", FAKE_PARK=0)
op("rwd", False, "машина рухається", FAKE_SPEED=12)
op("rwd", False, "цієї машини немає", FAKE_EGS="0F1F20")
op("awd", True, "xDrive ON (AWD) увімкнено", FAKE_MODE="RWD")
op("awd", True, "вже в режимі")
op("rwd", False, "DSC відмовив", FAKE_NRC="22")
op("install", False, "Спершу «xDrive ON (AWD)»", FAKE_MODE="RWD")
r = op("install", True, "Налаштування → xDrive mode")
installed = sorted(p.name for p in (nbt / "Plugins" / "NbtXdMode").iterdir())
ok = installed == sorted(xm.PLUGIN_FILES) and not (nbt / "Plugins" / "NbtDrift").exists() and \
    os.access(nbt / "Plugins" / "NbtXdMode" / "nbt_xdrive", os.X_OK) and not Path(xm.TEMP_HELPER).exists()
print(("ok   " if ok else "FAIL ") + "installed files %s, old NbtDrift gone, temp helper gone" % installed)
if not ok:
    FAILED.append("install files")
r = op("detect", True, "списку перевірених")
assert r["plugin"] == "installed"
op("rwd", True, "увімкнено")                        # now the plugin's own copy runs
op("uninstall", False, "Спершу «xDrive ON (AWD)»", FAKE_MODE="RWD")
op("uninstall", True, "видалено")
ok = not (nbt / "Plugins" / "NbtXdMode").exists() and (nbt / "hmi_restarts").read_text().count("restart") == 2
print(("ok   " if ok else "FAIL ") + "plugin folder removed, iDrive restarted twice")
if not ok:
    FAILED.append("uninstall files")
op("install", True, "тільки читання", FAKE_DSC="0F9999")
print("\n%d failed" % len(FAILED) if FAILED else "\nall passed")
sys.exit(1 if FAILED else 0)
