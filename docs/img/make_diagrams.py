# SPDX-License-Identifier: GPL-3.0-only
"""Draws the documentation diagrams (docs/img/<lang>_*.svg). python make_diagrams.py"""
BG = "#141416"; CARD = "#1f1f23"; LINE = "#3a3a40"; OR = "#f05a28"; TX = "#e9e9ec"; MU = "#9a9aa3"
MONO = "JetBrains Mono, Consolas, monospace"


def svg(w, h, body, title):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Segoe UI, Inter, Helvetica, Arial, sans-serif">
<title>{title}</title>
<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{MU}"/></marker>
<marker id="o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{OR}"/></marker>
<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="{OR}"/><stop offset="1" stop-color="{OR}" stop-opacity="0"/></linearGradient></defs>
<rect width="{w}" height="{h}" rx="14" fill="{BG}"/>
{body}</svg>'''


def box(x, y, w, h, t, sub=None, acc=False, size=15):
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{CARD}" stroke="{OR if acc else LINE}" stroke-width="{2 if acc else 1}"/>'
    ty = y + h / 2 + (-6 if sub else 5)
    s += f'<text x="{x + w / 2}" y="{ty}" text-anchor="middle" fill="{TX}" font-size="{size}" font-weight="600">{t}</text>'
    if sub:
        for i, l in enumerate(sub.split("|")):
            s += f'<text x="{x + w / 2}" y="{ty + 19 + i * 16}" text-anchor="middle" fill="{MU}" font-size="12">{l}</text>'
    return s


def arrow(x1, y1, x2, y2, col=MU, m="a", dash=False):
    d = ' stroke-dasharray="5 4"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="1.6" marker-end="url(#{m})"{d}/>'


def label(x, y, t, col=MU, anchor="middle", size=12, mono=False):
    f = f' font-family="{MONO}"' if mono else ""
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{col}" font-size="{size}"{f}>{t}</text>'


def head(t, sub):
    return (f'<rect x="28" y="26" width="5" height="34" fill="{OR}"/><text x="44" y="46" fill="{TX}" font-size="21" '
            f'font-weight="700">{t}</text><text x="44" y="64" fill="{MU}" font-size="13">{sub}</text>')


def architecture(U):
    b = head("NBT Tool — " + ("як усе з'єднано" if U else "how it all connects"),
             "Windows-програма → ENET → NBT (SSH) → шини машини" if U else "Windows app → ENET → NBT (SSH) → car buses")
    b += box(30, 95, 250, 395, "")
    b += label(155, 122, "NBT_Tool.exe", TX, size=16) + label(155, 140, "Windows · Python · CustomTkinter")
    tabs = [("SSH доступ / NBT" if U else "SSH access / NBT", "nbt_ssh_open.py · enet_diag.py"),
            ("iPhone · Apple Music FIX", "mediabt_fix.py"),
            ("Українська мова" if U else "Ukrainian language", "textdb_loc.py"), ("xDrive mode", "xdrive_mode.py"),
            ("Додатки" if U else "Apps", "apps_mode.py")]
    for i, (t, s) in enumerate(tabs):
        y = 158 + i * 64
        b += (f'<rect x="46" y="{y}" width="218" height="52" rx="7" fill="{"url(#g)" if i > 2 else "#2a2a30"}"/>'
              + label(60, y + 22, t, TX, "start", 14) + label(60, y + 40, s, TX if i > 2 else MU, "start", 11.5))
    b += box(350, 95, 260, 80, "ZGW", "шлюз · HSFZ TCP 6801" if U else "gateway · HSFZ TCP 6801")
    b += arrow(280, 135, 348, 135) + label(314, 127, "ENET")
    b += box(330, 235, 300, 255, "", acc=True)
    b += label(480, 261, "NBT (QNX 6.5)", TX, size=16) + label(480, 279, "root@169.254.199.99:22")
    items = [("/opt/conn/lib/iofs-mediabt.so", "Apple Music FIX"),
             ("ro/bmw/db/text.db", "Українська мова" if U else "Ukrainian language"),
             ("Plugins/NbtXdMode", "xDrive mode · nbt_xdrive"),
             ("Plugins/FaultCodes", "Fault memory · nbt_faults · faults.db")]
    for i, (t, s) in enumerate(items):
        y = 292 + i * 48
        b += (f'<rect x="346" y="{y}" width="268" height="42" rx="6" fill="#2a2a30"/>'
              + label(358, y + 18, t, TX, "start", 12.5, True) + label(358, y + 34, s, MU, "start", 11))
    b += arrow(480, 175, 480, 233) + label(488, 208, "UDS FD2E · FD2F · FDAC", anchor="start", size=11.5, mono=True)
    b += arrow(280, 360, 328, 360, OR, "o") + label(304, 352, "SSH", OR)
    # iDrive: the two pages the plugins add
    b += box(690, 95, 240, 118, "")
    b += label(810, 120, "iDrive", TX, size=16)
    pages = [("xDrive mode", "Налаштування" if U else "Settings"),
             ("Fault memory", "Інформація про авто" if U else "Vehicle information")]
    for i, (t, s) in enumerate(pages):
        y = 132 + i * 38
        b += (f'<rect x="704" y="{y}" width="212" height="32" rx="6" fill="#2a2a30"/>' + label(716, y + 21, t, TX, "start", 13)
              + label(906, y + 21, s, MU, "end", 11))
        x, ys = 664 - i * 14, 409 + i * 48                      # each plugin has its own dashed line to its page
        b += (f'<path d="M 614 {ys} H {x} V {y + 16} H 702" fill="none" stroke="{MU}" stroke-width="1.6" '
              f'stroke-dasharray="5 4" marker-end="url(#a)"/>')
    b += box(690, 235, 240, 255, "")
    b += label(810, 261, "MOST", TX, size=16) + label(810, 279, "діагностичний тунель 06.F0" if U else "diagnosis tunnel 06.F0")
    ecus = [("DSC 0x29", "DBE1 · 2E DB E1"), ("LMV 0x19", "4002"), ("EGS 0x18", "DA27 (P)"), ("DME 0x12", "01 0C · 01 0D")]
    for i, (t, s) in enumerate(ecus):
        y = 292 + i * 32
        b += (f'<rect x="704" y="{y}" width="212" height="27" rx="6" fill="#2a2a30"/>' + label(716, y + 18, t, TX, "start", 13)
              + label(906, y + 18, s, MU, "end", 11, True))
    b += (f'<rect x="704" y="426" width="212" height="52" rx="6" fill="#2a2a30" stroke="{OR}"/>'
          + label(716, 447, "Усі блоки машини" if U else "Every unit of the car", TX, "start", 13)
          + label(716, 467, "19 02 0C · 22 F1 50 · 14", MU, "start", 11, True))
    b += arrow(630, 478, 688, 478, OR, "o") + label(676, 470, "DSI", OR)
    b += label(30, 518, "Помаранчеве — робочий шлях: SSH з ПК, далі NBT сама говорить з блоками по MOST."
               if U else "Orange: the working path. SSH from the PC, then the NBT itself talks to the units over MOST.", anchor="start")
    b += label(30, 536, "Пунктир — сторінки iDrive, які додають плагіни. Вони працюють без ПК і без ENET."
               if U else "Dashed: the iDrive pages the plugins add. They work without the PC and without ENET.", anchor="start")
    return svg(960, 556, b, "NBT Tool architecture")


def textdb_format(U):
    b = head("text.db — " + ("формат файла" if U else "file format"),
             "/fs/sda0/opt/hmi/data/ro/bmw/db/text.db · 3 910 403 B · cksum 3977605546")
    segs = [(0, 170, "0x00", "header", "magic DE CA FB AD"), (170, 350, "0x20", "slot table", "256 × u32 BE"),
            (350, 520, "0x420 (1056)", "descriptors", "33 × 24 B"),
            (520, 900, "…", "payloads", "33 × " + ("стиснута мова" if U else "compressed language"))]
    for x0, x1, off, t, s in segs:
        b += (f'<rect x="{30 + x0}" y="100" width="{x1 - x0 - 4}" height="64" rx="6" fill="{CARD}" stroke="{OR if t == "payloads" else LINE}"/>'
              + label(40 + x0, 124, t, TX, "start", 14) + label(40 + x0, 144, s, MU, "start", 11.5) + label(30 + x0, 182, off, MU, "start", 11, True))
    b += label(30, 222, "Дескриптор слота (24 байти, big-endian)" if U else "Slot descriptor (24 bytes, big-endian)", TX, "start", 14)
    fields = [("22000001", "kind"), ("offset", "→ payload"), ("DEADBEEF", "marker"), ("00000000", "zero"),
              ("FFFFFFFF", "sentinel"), ("00000100", "count 256")]
    for i, (v, n) in enumerate(fields):
        x = 30 + i * 150
        b += (f'<rect x="{x}" y="232" width="144" height="48" rx="6" fill="#2a2a30"/>'
              + label(x + 72, 254, v, OR if v == "offset" else TX, size=13, mono=True) + label(x + 72, 272, n, size=11))
    b += label(30, 318, "Payload мови" if U else "Language payload", TX, "start", 14)
    x = 30
    for v, n, w in [("00000001", "mode = 1 (BE)", 140), ("size", "BE u32", 120), ("raw size", "LE u32", 120),
                    ("LZ bit stream (NRV2 / UCL)", "decoder from HmiMain3D", 520)]:
        st = f' stroke="{OR}"' if "LZ" in v else ""
        b += (f'<rect x="{x}" y="328" width="{w - 6}" height="48" rx="6" fill="#2a2a30"{st}/>'
              + label(x + (w - 6) / 2, 350, v, TX, size=13, mono=True) + label(x + (w - 6) / 2, 368, n, size=11))
        x += w
    b += arrow(640, 378, 640, 410) + label(648, 398, "decompress()", anchor="start", mono=True)
    b += f'<rect x="30" y="414" width="900" height="96" rx="8" fill="#0e0e10" stroke="{LINE}"/>'
    lines = ["FF FE   (UTF-16LE BOM)", "10", "29224 ⇥ " + ("Налаштування" if U else "Settings"), "79448 ⇥ Українська",
             "…  15 669 " + ("ключів у кожному слоті" if U else "keys in every slot")]
    for i, l in enumerate(lines):
        b += label(46, 436 + i * 17, l, OR if i == 0 else TX, "start", 12.5, True)
    for i, l in enumerate(["рядок = ключ ⇥ текст" if U else "line = key ⇥ text",
                           "слот 17 Русский · 2 English UK · 28 Čeština" if U else "slot 17 Russian · 2 English UK · 28 Czech",
                           "33 мови в одному файлі" if U else "33 languages in one file"]):
        b += label(560, 446 + i * 18, l, anchor="start")
    return svg(960, 530, b, "text.db format")


def pipeline(U):
    b = head("Як зроблено українську" if U else "How the Ukrainian pack is made",
             "від заводського text.db до встановлення в машину" if U else "from the factory text.db to the car")
    steps = [("factory text.db", "3 910 403 B|cksum 3977605546", False),
             ("nbt_textdb.py", "unpack 33 slots|→ slot-XX.txt", False),
             ("worklist.json", "6 585 " + ("унікальних рядків" if U else "unique strings") + "|13 789 " + ("ключів" if U else "keys"), False),
             ("uk_idx/*.tsv", "6 233 " + ("переклади" if U else "translations") + "|" + ("індекс ⇥ текст" if U else "index ⇥ text"), True),
             ("build_textdb.py", "слот + назва мови|розмір = заводський" if U else "slot + language name|size = factory", False)]
    for i, (t, s, a) in enumerate(steps):
        x = 30 + i * 184
        b += box(x, 100, 168, 92, t, s, acc=a, size=14)
        if i:
            b += arrow(x - 16, 146, x - 2, 146)
    for i, (t, s) in enumerate([("text_uk_slot17_multi.db", ("замість «Русский»" if U else "instead of Russian") + " · cksum 708759471"),
                                ("text_uk_inplace_v3.db", ("замість «English UK»" if U else "instead of English UK") + " · cksum 809060586")]):
        y = 240 + i * 70
        b += (f'<rect x="530" y="{y}" width="400" height="56" rx="8" fill="{CARD}" stroke="{OR}"/>'
              + label(546, y + 24, t, TX, "start", 14, True) + label(546, y + 43, s, MU, "start"))
    b += arrow(940, 146, 940, 360) if False else ""
    b += arrow(898, 192, 898, 238) + f'<path d="M 898 215 H 922 V 338 H 932" fill="none" stroke="{MU}" stroke-width="1.6" marker-end="url(#a)"/>'
    b += label(30, 258, "Встановлення (textdb_loc.py)" if U else "Install (textdb_loc.py)", TX, "start", 15)
    inst = ["1  " + ("бекап заводської бази на ПК + .orig на NBT" if U else "factory backup to the PC + .orig on the NBT"),
            "2  mount -uw /fs/sda0", "3  text.db.new → cksum " + ("перевірено" if U else "verified"),
            "4  mv text.db.new text.db   (istep " + ("лишається заводським" if U else "stays factory") + ")",
            "5  sync · mount -ur · " + ("перезавантаження NBT (ENET)" if U else "NBT reboot (ENET)")]
    for i, l in enumerate(inst):
        b += label(30, 286 + i * 22, l, MU if i else TX, "start", 13, True)
    b += label(30, 410, "Збірка відтворювана: build_textdb.py з тих самих файлів дає байт-у-байт ті самі .db (перевірено 20.12.2026)."
               if U else "Reproducible: build_textdb.py on the same inputs gives byte-identical .db files (checked 2026-12-20).", anchor="start")
    return svg(960, 430, b, "Localization pipeline")


def xdrive(U):
    cols = [("iDrive / NBT_Tool", 90), ("NbtXdMode / SSH", 265), ("nbt_xdrive", 440), ("DSYSMOSTServer", 615),
            ("DSC · LMV · EGS · DME", 820)]
    b = head("xDrive mode — " + ("що відбувається при натисканні" if U else "what happens on a press"),
             "без ENET і без заглушки в OBD: усе через MOST самої NBT" if U else "no ENET, no OBD plug: everything over the NBT's own MOST")
    for t, x in cols:
        b += (f'<rect x="{x - 80}" y="88" width="160" height="34" rx="7" fill="{CARD}" stroke="{OR if t == "nbt_xdrive" else LINE}"/>'
              + label(x, 110, t, TX, size=13) + f'<line x1="{x}" y1="122" x2="{x}" y2="690" stroke="{LINE}" stroke-dasharray="3 4"/>')
    X = {i: x for i, (t, x) in enumerate(cols)}
    seq = [(0, 1, "xDrive OFF (RWD)", 0), (1, 2, "sh -c nbt_xdrive rwd", 0), (2, 3, "DSIClientInit · 0x0F register", 0),
           (3, 2, "registry: 06F0 → " + ("тунель" if U else "tunnel"), 0),
           (2, 4, "22 F1 50 ×3  (" + ("номери ПЗ" if U else "software ids") + ")", 1),
           (2, 4, "22 DB E1 · 22 40 02  (" + ("режим" if U else "mode") + ")", 1), (2, 4, "01 0D · 01 0C · 22 DA 27", 1),
           (2, 2, "перевірки: список · 0 км/год · P · двигун · AWD · ≤3 с" if U else "checks: list · 0 km/h · P · engine · AWD · ≤3 s", 0),
           (2, 4, "2E DB E1 00", 1), (4, 2, "6E DB E1", 0), (2, 4, "read-back DBE1 + 4002", 1),
           (2, 1, "UI_MODE · UI_STATUS · UI_CAR", 0), (1, 0, "xDrive: OFF (RWD)", 0)]
    y = 150
    for a, c, t, k in seq:
        if a == c:
            b += (f'<rect x="{X[a] - 160}" y="{y - 16}" width="320" height="26" rx="6" fill="#2a2a30" stroke="{OR}"/>'
                  + label(X[a], y + 2, t, TX))
        else:
            b += arrow(X[a], y, X[c] + (-4 if c > a else 4), y, OR if k else MU, "o" if k else "a")
            b += label((X[a] + X[c]) / 2, y - 7, t, TX, mono=True)
        y += 41
    b += label(30, y + 8, "Помаранчеві стрілки — UDS у тунелі MOST: 63 F0 31 01 0F 0B &lt;ecu&gt; &lt;len&gt; &lt;uds&gt;. Перевірка не пройшла → запису немає."
               if U else "Orange arrows: UDS inside the MOST tunnel: 63 F0 31 01 0F 0B &lt;ecu&gt; &lt;len&gt; &lt;uds&gt;. A failed check → no write.", anchor="start")
    return svg(960, y + 30, b, "xDrive sequence")


if __name__ == "__main__":
    for lang in ("uk", "en"):
        U = lang == "uk"
        for name, fn in (("architecture", architecture), ("textdb_format", textdb_format),
                         ("localization_pipeline", pipeline), ("xdrive_sequence", xdrive)):
            open(f"{lang}_{name}.svg", "w", encoding="utf-8").write(fn(U))
