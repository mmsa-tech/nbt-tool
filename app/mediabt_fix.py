# SPDX-License-Identifier: GPL-3.0-only
"""
iPhone / Apple Music fix for the original BMW NBT (iofs-mediabt.so "no iAP over Bluetooth" patch).

Same patch, checksums and on-car steps as https://github.com/mmsa-tech/nbt-iphone-bt-audio-fix,
done over SSH from this program: no PuTTY/plink and no separate Python needed.

Every step is written to the log. Nothing on the head unit is changed unless the library on disk
is exactly the known original (size + SHA-256 + cksum), and every copy is checked before it is used.
"""
import hashlib
import os
import re
import socket
import time
from datetime import datetime
from pathlib import Path

from nbt_i18n import T

# ---- patch (identical to patch_mediabt.py in the repo) -------------------------------------------
SIZE = 96772
SHA_ORIG = "0ec8c8f004cc804419ce689a3529793a2f3b41c8ccc107c700209e027c6b0652"
SHA_PATCHED = "54570c11bf9435a259a3053247fb76665fe551d1f11e7e1376d7a7e865d18cd5"
CKSUM_ORIG = "658015005"
CKSUM_PATCHED = "3036674109"
PATCHES = [
    (0x65C9,
     "52528b55088b8280000000ffb0180900008d83adaeffff5068d30000008d83b8bbffff506a0252e8b7d5ffff83c420e9e3000000",
     "e912010000ff742404e8a5ddffff83c4048b4424048138696170007503c60078c3cccccccccccccccccccccccccccccccccccccc"),
    (0x6694, "e8e3dcffff", "e835ffffff"),
]

# ---- paths on the NBT ------------------------------------------------------------------------------
LIB = "/opt/conn/lib/iofs-mediabt.so"            # path the driver loads (may be redirected by a RAM test)
DISK_DIR = "/fs/sda0/opt/conn/lib"               # the real file on the system partition
DISK_LIB = DISK_DIR + "/iofs-mediabt.so"
DISK_ORIG = DISK_DIR + "/iofs-mediabt.so.orig"
DISK_NEW = DISK_DIR + "/iofs-mediabt.so.new"
RAM_DIR = "/fs/ram3/noiap"
RAM_LIB = RAM_DIR + "/iofs-mediabt.so"
RAM_ORIG = RAM_DIR + "/iofs-mediabt-orig.so"

ENV = ("export PATH=/boot/bin:/bin:/usr/bin:/opt/sys/bin "
       "LD_LIBRARY_PATH=/boot/lib:/lib:/opt/sys/lib:/opt/conn/lib:/opt/share/lib:/lib/graphics:/opt/hmi/lib; ")

RESTART_DRIVER = (
    "slay -f -Q io-fs-media_BT; sleep 5; "
    "pidin ar | grep io-fs-media_BT | grep -v grep || "
    "/opt/conn/bin/io-fs-media_BT -cattrs=16,maps=128,files=2k,pages=16,bundles=1,wads=0 -c meta=500k "
    "-d mediabt,verbose=5,nowplaying=1000; sleep 2; echo ---; pidin ar | grep io-fs-media_BT | grep -v grep"
)

DEFAULT_HOST = "169.254.199.99"
DEFAULT_PORT = 22
DEFAULT_USER = "root"
DEFAULT_PASSWORD = "ts&SK412"


class FixError(Exception):
    pass


class LinkError(FixError):
    """The NBT cannot be reached. link: ssh_closed (port 22 refuses), no_answer, lost (dropped while working)."""

    def __init__(self, link, text):
        self.link = link
        super().__init__(text)


DISK_WAIT = 12      # seconds: the NBT has no sync command; its qnx6 disks write everything out by themselves within ~10 s


def wait_for_disk(log):
    """A reset may follow: give the NBT time to write the new files to the disk."""
    log(T("Чекаю %d с, поки NBT запише зміни на диск…") % DISK_WAIT)
    time.sleep(DISK_WAIT)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def classify(data: bytes) -> str:
    if len(data) == SIZE:
        digest = sha256(data)
        if digest == SHA_ORIG:
            return "original"
        if digest == SHA_PATCHED:
            return "patched"
    return "unknown"


def patch_bytes(data: bytes, revert: bool = False) -> bytes:
    want_in, want_out = (SHA_PATCHED, SHA_ORIG) if revert else (SHA_ORIG, SHA_PATCHED)
    if len(data) != SIZE or sha256(data) != want_in:
        raise FixError(T("Файл не той, що очікувався (розмір %d, sha256 %s). Нічого не записано.")
                       % (len(data), sha256(data)))
    out = bytearray(data)
    for offset, orig_hex, new_hex in PATCHES:
        frm, to = (bytes.fromhex(new_hex), bytes.fromhex(orig_hex)) if revert else \
                  (bytes.fromhex(orig_hex), bytes.fromhex(new_hex))
        if out[offset:offset + len(frm)] != frm:
            raise FixError(T("Байти за зміщенням 0x%X не збігаються. Нічого не записано.") % offset)
        out[offset:offset + len(to)] = to
    if sha256(out) != want_out:
        raise FixError(T("Перевірка результату не пройшла. Нічого не записано."))
    return bytes(out)


def backup_directory() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    path = Path(base) / "NBT_SSH_GUI" / "mediabt_backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def fmt(value) -> str:
    return "%s %d" % value if isinstance(value, tuple) else T("немає")


def parse_cksum(text: str) -> dict:
    """'658015005 96772 /path' lines -> {path: (crc, size)}"""
    result = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
            result[parts[2]] = (parts[0], int(parts[1]))
    return result


# ---- SSH -------------------------------------------------------------------------------------------
class NbtShell:
    """Small paramiko wrapper: one exec channel per command, binary-safe stdin/stdout, full logging."""

    def __init__(self, host, port, user, password, log, connect_timeout=8.0):
        self.host, self.port, self.user, self.password = host, int(port), user, password
        self.log = log
        self.connect_timeout = connect_timeout
        self.transport = None

    def connect(self):
        import paramiko  # imported here so the GUI starts fast

        self.log(T("Підключення SSH до %s:%d як %s…") % (self.host, self.port, self.user))
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.connect_timeout)
        except OSError as exc:
            raise LinkError("ssh_closed" if isinstance(exc, ConnectionRefusedError) else "no_answer",
                            T("Порт %d на %s недоступний (%s). SSH відкрито? Див. вкладку «SSH доступ / NBT».")
                            % (self.port, self.host, exc))
        try:
            transport = paramiko.Transport(sock)
        except Exception as exc:
            sock.close()
            raise FixError(T("Помилка SSH-підключення: %s") % exc)
        try:
            transport.banner_timeout = 20
            transport.set_keepalive(10)          # a dead ENET link is noticed in seconds, not at the 60 s timeout
            # the NBT runs an old QNX sshd: allow the legacy algorithms PuTTY would also offer
            options = transport.get_security_options()

            def extend(current, wanted, known):
                return tuple(current) + tuple(w for w in wanted if w in known and w not in current)

            options.kex = extend(options.kex, ("diffie-hellman-group14-sha1", "diffie-hellman-group-exchange-sha1",
                                               "diffie-hellman-group1-sha1"), transport._kex_info)
            options.ciphers = extend(options.ciphers, ("aes128-cbc", "aes192-cbc", "aes256-cbc", "3des-cbc"),
                                     transport._cipher_info)
            options.digests = extend(options.digests, ("hmac-sha1", "hmac-md5"), transport._mac_info)
            options.key_types = extend(options.key_types, ("ssh-rsa", "ssh-dss"), transport._key_info)
            try:
                transport.start_client(timeout=20)
            except Exception as exc:
                raise LinkError("ssh_closed", T("SSH-рукостискання не вдалося: %s") % exc)   # so a VPN relay says it
            key = transport.get_remote_server_key()
            self.log(T("Сервер: %s · ключ %s %s") % (transport.remote_version, key.get_name(),
                                                      key.get_fingerprint().hex(":")))
            try:
                try:
                    transport.auth_password(self.user, self.password)
                except paramiko.BadAuthenticationType as exc:
                    if "keyboard-interactive" not in exc.allowed_types:
                        raise
                    transport.auth_interactive(self.user,
                                               lambda title, instr, prompts: [self.password] * len(prompts))
            except paramiko.AuthenticationException as exc:
                raise FixError(T("Вхід не вдався: невірний логін або пароль (%s).") % exc)
        except FixError:
            transport.close()
            raise
        except Exception as exc:
            transport.close()
            raise FixError(T("Помилка SSH-підключення: %s") % exc)
        self.transport = transport
        self.log(T("Вхід виконано."))

    def close(self):
        if self.transport is not None:
            self.transport.close()
            self.transport = None

    def run(self, command, stdin=None, timeout=60.0, quiet=False, binary=False, check=False, env=True):
        """Run one command. Returns (exit_code, stdout_bytes, stderr_text). exit_code None = timeout."""
        if not quiet:
            self.log("$ " + command)
        if self.transport is None or not self.transport.is_active():
            raise LinkError("lost", T("SSH-з'єднання розірвано."))
        channel = self.transport.open_session(timeout=15)
        try:
            channel.settimeout(1.0)
            channel.exec_command((ENV if env else "") + command)
            deadline = time.monotonic() + timeout
            if stdin is not None:
                view = memoryview(stdin)
                while view:
                    if time.monotonic() > deadline:
                        raise FixError(T("Тайм-аут передачі даних по SSH (%d с).") % timeout)
                    if channel.closed or not self.transport.is_active():
                        raise LinkError("lost", T("SSH-з'єднання розірвано під час передачі."))
                    try:
                        sent = channel.send(view[:32768])
                    except socket.timeout:
                        continue                    # slow flash write on the NBT: keep waiting until the deadline
                    if sent <= 0:
                        raise FixError(T("Канал SSH закрився під час передачі."))
                    view = view[sent:]
            channel.shutdown_write()
            out, err = bytearray(), bytearray()
            timed_out = False
            while True:
                got = False
                while channel.recv_ready():
                    out += channel.recv(65536)
                    got = True
                while channel.recv_stderr_ready():
                    err += channel.recv_stderr(65536)
                    got = True
                if channel.exit_status_ready() and channel.eof_received and not channel.recv_ready() \
                        and not channel.recv_stderr_ready():
                    break
                # (a closed channel also reports exit_status_ready(), so only the transport tells a drop)
                if not self.transport.is_active():
                    raise LinkError("lost", T("SSH-з'єднання розірвано під час виконання команди."))
                if time.monotonic() > deadline:
                    timed_out = True
                    break
                if not got:
                    time.sleep(0.02)
            code = None if timed_out else channel.recv_exit_status()
        finally:
            try:
                channel.close()
            except Exception:
                pass
        err_text = err.decode("utf-8", "replace")
        if not quiet:
            if not binary:
                for line in out.decode("utf-8", "replace").splitlines():
                    self.log("  " + line)
            else:
                self.log("  " + T("[отримано %d байт]") % len(out))
            for line in err_text.splitlines():
                self.log("  ! " + line)
            if timed_out:
                self.log("  " + T("[тайм-аут %d с]") % timeout)
            elif code:
                self.log("  " + T("[код виходу %d]") % code)
        if check and code != 0:
            raise FixError(T("Команда не виконалась (код %s): %s") % (code, command))
        return code, bytes(out), err_text

    def text(self, command, **kwargs):
        code, out, _ = self.run(command, **kwargs)
        return code, out.decode("utf-8", "replace")

    def read_file(self, path):
        code, out, err = self.run("cat " + path, binary=True)
        if code != 0:
            raise FixError(T("Не вдалося прочитати %s: %s") % (path, err.strip() or code))
        return out

    def cksum(self, *paths):
        _, text = self.text("cksum " + " ".join(paths))
        return parse_cksum(text)

    def exists(self, path):
        code, text = self.text("if [ -f %s ]; then echo yes; else echo no; fi" % path, quiet=True)
        answer = text.strip()
        if code != 0 or not answer.endswith(("yes", "no")):
            raise FixError(T("Не вдалося перевірити наявність %s (код %s).") % (path, code))
        return answer.endswith("yes")


# ---- operations ------------------------------------------------------------------------------------
class MediaBtFix:
    """All operations return a dict for the GUI: {"success": bool, "state": str, "message": str, ...}."""

    def __init__(self, shell: NbtShell, log):
        self.sh = shell
        self.log = log

    # helpers
    def _step(self, text):
        self.log("")
        self.log("▶ " + text)

    def _save_local(self, data, label):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = backup_directory() / ("iofs-mediabt_%s_%s_%s.so" % (self.sh.host.replace(":", "_"), label, stamp))
        path.write_bytes(data)
        self.log(T("Копію збережено на ПК: %s") % path)
        return path

    def _disk_state(self):
        data = self.sh.read_file(DISK_LIB)
        kind = classify(data)
        self.log(T("Бібліотека на диску: %d байт · sha256 %s… · %s") % (len(data), sha256(data)[:16], {
            "original": T("ОРИГІНАЛ"), "patched": T("Apple Music FIX ВСТАНОВЛЕНО"), "unknown": T("НЕВІДОМА ВЕРСІЯ")}[kind]))
        return data, kind

    def _backup_state(self):
        """Backup of the original on the head unit: 'ok' (exact original), 'bad' (exists, not original), 'missing'."""
        if not self.sh.exists(DISK_ORIG):
            self.log(T("Бекап на магнітолі (%s): немає") % DISK_ORIG)
            return "missing"
        orig = self.sh.cksum(DISK_ORIG).get(DISK_ORIG)
        if orig == (CKSUM_ORIG, SIZE):
            self.log(T("✔ Бекап на магнітолі (%s): є, це оригінал (%s)") % (DISK_ORIG, fmt(orig)))
            return "ok"
        self.log(T("⚠ Бекап на магнітолі (%s): є, але НЕ оригінал (%s)") % (DISK_ORIG, fmt(orig)))
        return "bad"

    def _upload(self, data, path, expect_cksum):
        self.log(T("Завантаження %d байт у %s…") % (len(data), path))
        directory = path.rsplit("/", 1)[0]
        code, text = self.sh.text("mkdir -p %s; cat > %s; chmod 755 %s; cksum %s" % (directory, path, path, path),
                                  stdin=data)
        got = parse_cksum(text).get(path)
        if got != (expect_cksum, SIZE):
            raise FixError(T("Контрольна сума після завантаження не збігається: %s (очікувалось %s %d).")
                           % (fmt(got), expect_cksum, SIZE))
        self.log(T("✔ Копія в RAM перевірена: %s %d") % got)

    def _mount_rw(self):
        self.sh.run("mount -uw /fs/sda0", check=True)

    def _mount_ro(self):
        """Back to read-only. Must never raise: it runs in finally and would hide the real error."""
        try:
            code, _, _ = self.sh.run("cd /; mount -ur /fs/sda0", timeout=30)
        except Exception as exc:
            code = "%s" % exc
        if code != 0:
            self.log(T("⚠ Не вдалося повернути /fs/sda0 у режим «тільки читання». Після перезапуску магнітоли він і так буде лише для читання."))

    def _replace_on_disk(self, source, expect_cksum, keep_original):
        """cp source -> .new, check, mv over the library. Partition is always put back to read-only."""
        self._mount_rw()
        try:
            sums = self.sh.cksum(DISK_LIB)
            self.log(T("Поточний файл: %s") % fmt(sums.get(DISK_LIB)))
            if keep_original:
                if self.sh.exists(DISK_ORIG):
                    orig = self.sh.cksum(DISK_ORIG).get(DISK_ORIG)
                    if orig != (CKSUM_ORIG, SIZE):
                        raise FixError(T("На NBT уже є %s, але це не оригінал (%s). Зупинено, нічого не змінено.")
                                       % (DISK_ORIG, fmt(orig)))
                    self.log(T("Оригінал уже збережено раніше: %s") % DISK_ORIG)
                else:
                    self.sh.run("cp %s %s" % (DISK_LIB, DISK_ORIG), check=True)
                    orig = self.sh.cksum(DISK_ORIG).get(DISK_ORIG)
                    if orig != (CKSUM_ORIG, SIZE):
                        self.sh.run("rm -f " + DISK_ORIG)    # our own fresh copy is broken: do not keep it
                        raise FixError(T("Копія оригіналу на NBT пошкоджена (%s). Зупинено до заміни.") % fmt(orig))
                    self.log(T("✔ Оригінал збережено на NBT: %s") % DISK_ORIG)
            self.sh.run("cp %s %s && chmod 775 %s" % (source, DISK_NEW, DISK_NEW), check=True)
            new = self.sh.cksum(DISK_NEW).get(DISK_NEW)
            if new != (expect_cksum, SIZE):
                self.sh.run("rm -f " + DISK_NEW)
                raise FixError(T("Новий файл на NBT не збігається (%s). Зупинено до заміни.") % fmt(new))
            self.log(T("✔ Новий файл перевірено: %s %d") % new)
            # the library has a second hard link elsewhere: replace with mv, do not overwrite in place
            self.sh.run("mv -f %s %s" % (DISK_NEW, DISK_LIB), check=True)
            final = self.sh.cksum(DISK_LIB).get(DISK_LIB)
            if final != (expect_cksum, SIZE):
                raise FixError(T("Після заміни контрольна сума неочікувана: %s") % fmt(final))
            self.log(T("✔ Файл замінено: %s %d") % final)
        finally:
            self._mount_ro()

    # operations
    def check(self):
        self._step(T("Перевірка стану"))
        data, kind = self._disk_state()
        sums = self.sh.cksum(LIB)
        active = sums.get(LIB)
        self.log(T("Активний шлях %s: %s") % (LIB, fmt(active)))
        _, listing = self.sh.text("ls -l %s" % LIB)
        redirected = "->" in listing and RAM_DIR in listing
        if redirected:
            self.log(T("Зараз активна тестова копія з RAM (до перезапуску магнітоли)."))
        backup = self._backup_state()
        self.log(T("Медіа-джерела (дивись: має грати /fs/avrcp0, не /fs/btipod):"))
        self.sh.run("qdbc -d mme 'select ccid,msid from nowplaying where ccid=1;'; "
                    "qdbc -d mme 'select msid,mountpath from mediastores where available=1;'", timeout=20)
        message = {
            "original": T("Оригінал. Apple Music FIX не встановлено."),
            "patched": T("Apple Music FIX встановлено."),
            "unknown": T("Невідома версія бібліотеки: цей патч до неї не підходить."),
        }[kind]
        if redirected and kind == "original":
            message += " " + T("Тест у RAM активний.")
        return {"success": True, "state": kind, "message": message, "ram_test": redirected, "backup": backup}

    # what is the phone connected through right now (read-only: media database queries only)
    SOURCES = (
        ("/fs/btipod", "iPod через Bluetooth (iAP)", "ipod_bt"),
        ("/fs/avrcp", "Bluetooth A2DP/AVRCP (звичайний плеєр)", "a2dp"),
        ("/fs/ipod", "iPod/iPhone по USB (iAP)", "ipod_usb"),
        ("/fs/usb", "USB-накопичувач", "usb"),
        ("/fs/cd", "CD/DVD", "cd"),
        ("/fs/sda1", "Жорсткий диск (музика на HDD)", "hdd"),
    )

    @classmethod
    def describe_source(cls, path):
        for prefix, text, code in cls.SOURCES:
            if path.startswith(prefix):
                return T(text), code
        return path, "other"

    @staticmethod
    def _qdbc_rows(text):
        """Parse BMW qdbc output. Data rows look like 'NNNNN: |v1|v2|...|'; header lines are ignored."""
        rows = []
        for line in text.splitlines():
            match = re.match(r"^\d+:\s*\|(.*)\|\s*$", line.strip())
            if match:
                rows.append([cell.strip() for cell in match.group(1).split("|")])
        return rows

    def media(self):
        self._step(T("Що підключено і через що грає"))
        _, stores = self.sh.text("qdbc -d mme 'select msid,mountpath,name from mediastores where available=1;'",
                                 timeout=20)
        store_rows = self._qdbc_rows(stores)
        if not any(len(r) >= 2 and r[1].startswith("/fs/") for r in store_rows):   # older schema w/o name column
            _, stores = self.sh.text("qdbc -d mme 'select msid,mountpath from mediastores where available=1;'",
                                     timeout=20)
            store_rows = self._qdbc_rows(stores)
        _, playing = self.sh.text("qdbc -d mme 'select ccid,msid from nowplaying where ccid=1;'", timeout=20)
        paths = {}
        for row in store_rows:
            if len(row) >= 2 and row[0].isdigit() and row[1].startswith("/fs/"):
                paths[row[0]] = (row[1], row[2] if len(row) >= 3 else "")
        msid = None
        for row in self._qdbc_rows(playing):
            if len(row) >= 2 and row[0] == "1":
                msid = row[1]
        self.log("")
        self.log(T("Доступні джерела:"))
        if not paths:
            self.log("  " + T("немає (жоден пристрій не підключено або база ще не готова)"))
        bluetooth = []
        for key, (path, name) in sorted(paths.items(), key=lambda item: int(item[0])):
            text, code = self.describe_source(path)
            if code in ("ipod_bt", "a2dp"):
                bluetooth.append(code)
            self.log("  msid %s · %s · %s%s" % (key, path, text, (" · " + name) if name else ""))
        if msid and msid in paths:
            path, name = paths[msid]
            text, code = self.describe_source(path)
            self.log(("✔ " if code != "ipod_bt" else "⚠ ") + T("Зараз грає: %s (%s)") % (text, path))
            if code == "ipod_bt":
                message = T("Грає через iPod по Bluetooth (iAP): Apple Music FIX НЕ діє, iPhone почне з першої пісні.")
            elif code == "a2dp":
                message = T("Грає через Bluetooth A2DP/AVRCP — звичайний плеєр, Apple Music FIX працює ✔")
            else:
                message = T("Зараз грає: %s") % text
            if name:
                message += " · " + name
        elif msid:
            message = T("Грає джерело msid %s, але його шлях не знайдено (див. журнал).") % msid
            code = "other"
        else:
            code = "none"
            message = T("Зараз нічого не грає.") + (" " + T("Bluetooth-аудіо підключено.") if bluetooth else "")
        return {"success": True, "state": None, "media": code, "message": message}

    def install(self):
        self._step(T("1/5 Читання бібліотеки з NBT"))
        data, kind = self._disk_state()
        if kind == "patched":
            sums = self.sh.cksum(DISK_LIB)
            self.log("cksum: %s" % fmt(sums.get(DISK_LIB)))
            return {"success": True, "state": "patched", "message": T("Apple Music FIX уже встановлено. Нічого не змінено.")}
        if kind == "unknown":
            self._save_local(data, "unknown")
            raise FixError(T("Невідома версія бібліотеки (інша версія ПЗ NBT?). Нічого не змінено."))
        self._step(T("2/5 Резервна копія оригіналу на ПК"))
        self._save_local(data, "orig")
        self._step(T("3/5 Патч на ПК"))
        patched = patch_bytes(data)
        self.log(T("✔ Патч застосовано: 57 байт у 2 місцях, sha256 %s…") % sha256(patched)[:16])
        self._step(T("4/5 Завантаження в RAM NBT і перевірка"))
        self._upload(patched, RAM_LIB, CKSUM_PATCHED)
        self._step(T("5/5 Встановлення на диск NBT"))
        self._replace_on_disk(RAM_LIB, CKSUM_PATCHED, keep_original=True)
        disk = self.sh.cksum(DISK_LIB).get(DISK_LIB)
        if disk != (CKSUM_PATCHED, SIZE):
            raise FixError(T("Фінальна перевірка не пройшла: %s") % fmt(disk))
        self.log(T("✔ Фінальна перевірка: %s %d") % disk)
        return {"success": True, "state": "patched", "restart": True, "backup": "ok",
                "message": T("Apple Music FIX встановлено. Запрацює після перезавантаження NBT.")}

    def ram_test(self):
        self._step(T("1/3 Читання бібліотеки з NBT"))
        data, kind = self._disk_state()
        if kind == "patched":
            return {"success": True, "state": "patched",
                    "message": T("Apple Music FIX уже встановлено на диск, тест не потрібен.")}
        if kind == "unknown":
            raise FixError(T("Невідома версія бібліотеки. Нічого не змінено."))
        self._save_local(data, "orig")
        self._step(T("2/3 Патч і завантаження в RAM"))
        patched = patch_bytes(data)
        self._upload(patched, RAM_LIB, CKSUM_PATCHED)
        self._step(T("3/3 Підміна шляху і перезапуск драйвера BT-аудіо"))
        _, listing = self.sh.text("ls -l %s" % LIB)
        link = "" if ("->" in listing and RAM_DIR in listing) else "ln -sP %s %s; " % (RAM_LIB, LIB)
        self.sh.text(link + RESTART_DRIVER, timeout=45)
        _, check = self.sh.text("pidin ar | grep io-fs-media_BT | grep -v grep")
        if "io-fs-media_BT" not in check:
            raise FixError(T("Драйвер io-fs-media_BT не запущено! Перезапусти магнітолу (кнопка ~30 с)."))
        self.log(T("✔ Драйвер працює з патченою копією з RAM."))
        return {"success": True, "state": "original", "ram_test": True,
                "message": T("Тест активний до перезапуску магнітоли. Увімкни Bluetooth на iPhone і перевір, що продовжується та сама пісня.")}

    def revert(self):
        self._step(T("1/3 Читання бібліотеки з NBT"))
        data, kind = self._disk_state()
        self._step(T("2/3 Бекап на магнітолі"))
        backup = self._backup_state()
        if kind == "original":
            return {"success": True, "state": "original", "backup": backup,
                    "message": T("На диску вже оригінал. Нічого не змінено.")}
        if backup == "ok":
            source = DISK_ORIG
            self.log(T("✔ Відкат з бекапу на магнітолі: %s") % DISK_ORIG)
        elif kind == "patched":
            self.log(T("Бекапу на магнітолі немає — відновлюю оригінал з патченого файлу на ПК."))
            original = patch_bytes(data, revert=True)
            self.log(T("✔ Оригінал відновлено з патченого файлу на ПК."))
            self._upload(original, RAM_ORIG, CKSUM_ORIG)
            source = RAM_ORIG
        else:
            self._save_local(data, "unknown")
            raise FixError(T("Невідома версія бібліотеки і немає правильного бекапу на магнітолі. Нічого не змінено."))
        self._step(T("3/3 Повернення оригіналу на диск NBT"))
        self._replace_on_disk(source, CKSUM_ORIG, keep_original=False)
        return {"success": True, "state": "original", "restart": True, "backup": backup,
                "message": T("Оригінал повернено. Запрацює після перезавантаження NBT.")}


def run_operation(name, host, port, user, password, log):
    """Entry point for the GUI thread."""
    started = time.monotonic()
    shell = None
    try:
        shell = NbtShell(host, port, user, password, log)
        shell.connect()
        fix = MediaBtFix(shell, log)
        result = getattr(fix, name)()
    except FixError as exc:
        log("✖ " + str(exc))
        result = {"success": False, "state": None, "message": str(exc), "link": getattr(exc, "link", None)}
    except Exception as exc:  # network drop, paramiko errors, ...
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "state": None, "message": T("Помилка: %s") % exc}
    finally:
        if shell is not None:
            try:
                shell.close()
            except Exception:
                pass
    log(T("Час: %.1f с") % (time.monotonic() - started))
    result.update({"operation": name, "host": host, "time": datetime.now().isoformat(timespec="seconds")})
    return result
