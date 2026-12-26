# SPDX-License-Identifier: GPL-3.0-only
"""PC test of apps_mode: the NBT is a temporary folder, its shell is Git Bash (cksum, mv, ls as on QNX).

    py -3.13 -B test_apps_mode.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apps_mode  # noqa: E402
import mediabt_fix  # noqa: E402
import plugin_ids  # noqa: E402

mediabt_fix.DISK_WAIT = 0

BASH = next((p for p in (r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")) if p and Path(p).exists()), "bash")
class FakeShell:
    def __init__(self, root, log):
        self.root, self.log, self.commands = root, log, []

    def connect(self):
        pass

    def close(self):
        pass

    def run(self, command, stdin=None, timeout=60.0, quiet=False, check=False, **kw):
        self.commands.append(command)
        p = subprocess.run([BASH, "-c", command], input=stdin or b"", capture_output=True, timeout=timeout)
        if check and p.returncode:
            raise apps_mode.FixError("command failed: %s\n%s" % (command, p.stderr.decode()))
        return p.returncode, p.stdout, p.stderr.decode()


def main():
    tmp = Path(tempfile.mkdtemp(prefix="nbt_apps_"))
    root = tmp.as_posix()
    (tmp / "Plugins/NbtXdMode").mkdir(parents=True)
    (tmp / "Plugins/NbtXdMode/NbtXdMode.manifest").write_text("<id>500</id>")
    (tmp / "lib").mkdir()
    for name in apps_mode.FRAMEWORK:
        shutil.copyfile(HERE / "xdrive_src/hmi-libs" / name, tmp / "lib" / name)
    apps_mode.PLUGINS, apps_mode.FRAMEWORK_DIR = root + "/Plugins", root + "/lib"
    shells = []

    def shell(self):
        shells.append(FakeShell(root, self.log))
        return shells[-1]
    apps_mode.AppsMode._shell = shell
    lines = []
    ctx = {"ssh": {}, "plugins": [a["plugin"] for a in apps_mode.load_index()["apps"]], "engine": "MEVD1724"}
    failures = []
    own = {a["plugin"]: a["etch"] for a in apps_mode.load_index()["apps"]}
    own["NbtXdMode"] = int((HERE / "xdrive/NbtXdMode.manifest").read_text().split("<id>")[1].split("<")[0])

    def check(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        if not ok:
            failures.append(name)

    # the pages from myNBT keep its ids (216-228); only our own ones start at 500
    check("ids in the files are the ones plugin_ids knows",
          {p: n for p, n in own.items() if n >= plugin_ids.FIRST_OWN} == plugin_ids.OWN)
    r = apps_mode.run_operation("status", ctx, lines.append)
    check("status: all absent", r["success"] and set(r["apps"].values()) == {"absent"})
    r = apps_mode.run_operation("install", ctx, lines.append)
    check("install: success", r["success"])
    check("install: all installed", set(r.get("apps", {}).values()) == {"installed"})
    d = tmp / "Plugins/FaultCodes"
    check("no engine table for Fault memory", not (d / "channels").exists())
    check("channels: N20 file", (tmp / "Plugins/TuningHealth/channels").read_text().startswith("12 4205 2 0.078125 1 0 0\n"))
    check("channels: Engine N20 file", (tmp / "Plugins/EngineN20/channels").read_text().startswith(
        "12 4B23 2 1 1 0 0\n12 4B32 2 1 1 0 0\n"))
    check("fault texts copied whole", (d / "faults.db").read_bytes() == (HERE / "apps/FaultCodes/faults.db").read_bytes())
    check("armed written", (d / "armed").read_text() == "1\n")
    check("no tmp left", not list(tmp.glob("Plugins/*/*.tmp")))
    cmds = [c for c in shells[1].commands if "FaultCodes" in c]
    manifest_at = max(i for i, c in enumerate(cmds) if "FaultCodes.manifest.tmp' &&" in c)
    check("manifest copied after every other file", all(
        i < manifest_at for i, c in enumerate(cmds) if ".tmp' && cksum" in c and "manifest" not in c
        and "armed" not in c and "channels" not in c))
    (d / "disabled").write_text("1\n")
    r = apps_mode.run_operation("status", ctx, lines.append)
    check("status: disabled seen", r["apps"]["FaultCodes"] == "disabled")
    (tmp / "Plugins/FaultCodes/nbt_faults").write_bytes(b"changed")
    r = apps_mode.run_operation("status", ctx, lines.append)
    check("status: changed file = outdated", r["apps"]["FaultCodes"] == "outdated")
    # an Etch clash refuses before anything is copied
    (tmp / "Plugins/Other").mkdir()
    (tmp / "Plugins/Other/Other.manifest").write_text(
        "<plugin><!-- <id>7</id> --><pluginAppConnector><type>Etch</type>\r\n<id> 501 </id></pluginAppConnector></plugin>")
    r = apps_mode.run_operation("install", dict(ctx, plugins=["FaultCodes"]), lines.append)
    check("etch clash refused", not r["success"] and "Other" in r["message"])
    # the list of ids: taken, double, stock, without an id, free
    (tmp / "Plugins/Aacp").mkdir()
    (tmp / "Plugins/Aacp/Aacp.manifest").write_text("<id>211</id>")
    (tmp / "Plugins/Old").mkdir()
    (tmp / "Plugins/Old/Old.manifest").write_text("<id>211</id>")
    (tmp / "Plugins/Next").mkdir()
    (tmp / "Plugins/Next/Next.manifest").write_text("<id>503</id>")
    (tmp / "Plugins/NoId").mkdir()
    (tmp / "Plugins/NoId/NoId.manifest").write_text("<plugin></plugin>")
    (tmp / "ro/Stock").mkdir(parents=True)
    (tmp / "ro/Stock/Stock.manifest").write_text("<id>3</id>")
    plugin_ids.read.__defaults__ = (plugin_ids.PLUGINS, (root + "/ro", root + "/missing"))
    lines.clear()
    r = apps_mode.run_operation("ids", ctx, lines.append)
    check("ids: taken and free", r["success"] and "3, 211, 216, 217, 223, 225, 226, 227, 228, 500, 501, 502, 503" in r["message"]
          and "504, 505, 506, 507, 508" in r["message"])
    check("ids: double shown", any("211" in l and "Aacp, Old" in l for l in lines))
    check("ids: stock marked, plugin without an id listed", any("Stock (" in l for l in lines)
          and any("NoId" in l for l in lines))
    check("ids: only reads", not any(w in c for c in shells[-1].commands for w in ("rm ", "mv ", "cat >", "mkdir")))
    check("ids: a cut listing is not taken for free", plugin_ids.parse("@@NBTID /x/A/A.manifest\n<id>1</id>") is None)
    for name in ("Other", "Aacp", "Old", "Next", "NoId"):
        shutil.rmtree(tmp / "Plugins" / name)
    # a framework without the symbols refuses
    (tmp / "lib/libCoreFramework.A.so").write_bytes((HERE / "xdrive_src/hmi-libs/libAppFramework.A.so").read_bytes())
    r = apps_mode.run_operation("install", dict(ctx, plugins=["FaultCodes"]), lines.append)
    check("missing framework symbols refused", not r["success"])
    shutil.copyfile(HERE / "xdrive_src/hmi-libs/libCoreFramework.A.so", tmp / "lib/libCoreFramework.A.so")
    # the room on the NBT, as df -k, du -sk and pidin info print it
    script = apps_mode.SPACE_SCRIPT
    fake = ("printf 'Filesystem 1K-blocks Used Available Capacity Mounted on\\n/dev/hd0t177 200000 180000 %d 90%%%% "
            "/var/opt\\n/dev/ram3 32768 1024 31744 3%%%% /fs/ram3\\n##\\n90000 /x/Plugins/NbtAa\\n40 /x/Plugins/NbtXdMode\\n##\\n"
            "CPU:X86 Release:6.5.0 FreeMem:182Mb/512Mb\\n'")
    apps_mode.SPACE_SCRIPT = fake % 21000
    lines.clear()
    r = apps_mode.run_operation("install", dict(ctx, plugins=["FaultCodes"]), lines.append)
    check("space: too little refused", not r["success"] and "замало" in r["message"])
    check("space: foreign plugin listed", any("NbtAa 90000" in l for l in lines))
    check("space: only the foreign plugin marked so", any("NbtAa 90000 КБ (чужий), " in l and "NbtXdMode 40 КБ" in l
                                                        and l.count("(чужий)") == 1 for l in lines))
    check("space: memory shown", any("182" in l and "512" in l for l in lines))
    apps_mode.SPACE_SCRIPT = fake % 90000
    r = apps_mode.run_operation("install", dict(ctx, plugins=["FaultCodes"]), lines.append)
    check("space: enough installs", r["success"])
    apps_mode.SPACE_SCRIPT = script
    r = apps_mode.run_operation("logs", ctx, lines.append)
    check("logs: runs", r["success"])
    r = apps_mode.run_operation("uninstall", ctx, lines.append)
    check("uninstall: all absent", r["success"] and set(r["apps"].values()) == {"absent"})
    check("other plugin untouched", (tmp / "Plugins/NbtXdMode/NbtXdMode.manifest").exists())
    shutil.rmtree(tmp, ignore_errors=True)
    print("%d failed" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
