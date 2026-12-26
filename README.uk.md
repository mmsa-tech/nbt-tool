<div align="center">

# NBT Tool

**Windows-програма для BMW NBT (F-серія): SSH, iPhone / Apple Music, українська мова, xDrive mode, додатки iDrive**

`1.6.8` · by **MMSA TECH** · [English](README.md) | Українська

<img src="docs/img/uk_tab0.png" alt="NBT Tool — головне вікно" width="900">

</div>

---

## Що це

NBT Tool — один `.exe` для Windows, який робить із головним пристроєм **BMW NBT** (звичайний NBT, не EVO) те,
на що зазвичай потрібні E-Sys, PuTTY, WinSCP і ручні команди:

| | Функція | Що робить | Докладно |
|---|---|---|---|
| 🔑 | **SSH доступ / NBT** | Знаходить машину по ENET, відкриває SSH на NBT (UDS FD2E → FD2F → FDAC), перевіряє порт 22, перезавантажує NBT | [docs/uk/01-ssh.md](docs/uk/01-ssh.md) |
| 🎵 | **iPhone · Apple Music FIX** | Патч `iofs-mediabt.so`: iPhone грає як звичайне Bluetooth-аудіо, Apple Music не стартує з першої пісні за алфавітом | [docs/uk/02-apple-music-fix.md](docs/uk/02-apple-music-fix.md) |
| 🇺🇦 | **Українська мова** | Українська замість «Русский» або «English UK» у `text.db`, з бекапом, перевіркою cksum і відкатом. BMW і BMW i | [docs/uk/03-ukrainian.md](docs/uk/03-ukrainian.md) |
| ⚙️ | **xDrive mode** | Вимкнути / увімкнути передній привід (RWD / AWD) з ПК або прямо з меню iDrive, без заглушки в OBD | [docs/uk/04-xdrive-mode.md](docs/uk/04-xdrive-mode.md) |
| 🩺 | **Додатки** | Ставить додатки iDrive. Зараз: **Fault memory** — помилки всіх блоків машини з описом прямо в iDrive | [docs/uk/07-apps.md](docs/uk/07-apps.md) |

Плюс: [як зібрати exe](docs/uk/05-build.md) · [скрипти мовних пакетів](docs/uk/06-language-tools.md) ·
[журнал змін](app/CHANGELOG.txt)

## Як усе з'єднано

<img src="docs/img/uk_architecture.svg" alt="Архітектура" width="900">

- Перша вкладка говорить зі шлюзом **ZGW** по ENET (HSFZ, TCP 6801) і відкриває SSH на NBT.
- Решта вкладок працюють **тільки через SSH** (paramiko, вшитий у exe). PuTTY, plink і окремий Python не потрібні.
- xDrive mode і Fault memory не потребують ENET: програми `nbt_xdrive` і `nbt_faults` на самій NBT говорять з блоками по шині **MOST**.

## Скриншоти

### Вікна програми

| SSH доступ / NBT | iPhone · Apple Music FIX |
|---|---|
| <img src="docs/img/uk_tab0.png" width="440"> | <img src="docs/img/uk_tab1.png" width="440"> |
| **Українська мова** | **xDrive mode** |
| <img src="docs/img/uk_tab2_loc.png" width="440"> | <img src="docs/img/uk_tab3_xd.png" width="440"> |
| **Додатки** | **Вікна програми** |
| <img src="docs/img/uk_tab4_apps.png" width="440"> | <img src="docs/img/uk_popup.png" width="440"> |

> Вікна зняті з програми 1.6.2. Де показано стан після
> операції, замість машини працювала імітація з тестів або тестова папка. Знімок вікна складено з двох кадрів.

### Додатки в iDrive

**Fault memory** — помилки всіх блоків машини прямо на екрані NBT. [Докладно](docs/uk/07-apps.md)

| Головний екран: усі блоки | Блок: його помилки |
|---|---|
| <img src="docs/img/idrive_fault_overview.png" width="440"> | <img src="docs/img/idrive_fault_unit.png" width="440"> |

> Знято в емуляторі NBT, машина і помилки вигадані.

## Швидкий старт

1. **Зібрати exe** (раз): Python 3.13 → двічі клацнути `app\build.bat` → `app\dist\NBT_Tool_1.6.8.exe`. Докладно: [05-build](docs/uk/05-build.md).
2. **Під'єднати ENET-кабель** до OBD, увімкнути запалювання, закрити E-Sys / ISTA.
3. Вкладка **SSH доступ / NBT** → «ЗНАЙТИ АВТОМОБІЛЬ» → «ВІДКРИТИ SSH».
4. Далі будь-яка вкладка. Кожна операція пише кожен крок у журнал праворуч. Журнал можна скопіювати або зберегти.

## Робота через VPN

Машина може бути підключена до іншого ПК, а NBT Tool працювати на твоєму. Для цього на першій вкладці є галочка
«Через VPN».

Для неї потрібна **[e.d.s://remote](https://github.com/mmsa-tech/e.d.s-remote)** — моя інша програма, для ПК біля машини: вона
передає порти машини через будь-який VPN. [Завантажити](https://github.com/mmsa-tech/e.d.s-remote/releases/latest) · як користуватися
з NBT Tool: [docs/uk/01-ssh.md](docs/uk/01-ssh.md#через-vpn). **Протестовано на реальній машині.** По ENET-кабелю все працює без неї.

## Безпека — як програма захищає машину

- **Нічого не змінюється, якщо файл на NBT не той, що очікується.** Перед заміною перевіряються розмір, cksum і SHA-256.
- **Кожен файл після завантаження перевіряється** (POSIX `cksum`), і тільки потім ставиться на місце через `mv`.
- **Бекап завжди спершу:** оригінал зберігається на ПК (`backups\`, `textdb_backups\`) і на NBT (`.orig`).
- **Розділ `/fs/sda0` завжди повертається в read-only**, навіть після помилки.
- **xDrive mode:** запис у DSC тільки на перевіреній машині, при 0 км/год, у P і з заведеним двигуном. Після запису режим перечитується.
- **Fault memory** лише читає. Стирає по одному блоку, після підтвердження, із заглушеним двигуном і на місці.

## Структура репо

```
app/                      програма (те, що збирається в exe)
  nbt_tool.py             вікно: меню, вкладки, журнал
  nbt_ssh_open.py         відкриття SSH по ENET (UDS + seed/key)
  vpn_link.py             робота через VPN: зв'язок з e.d.s://remote
  nbt_dialog.py           власні вікна програми
  enet_diag.py            HSFZ: пошук ZGW, перезавантаження NBT
  mediabt_fix.py          Apple Music FIX + SSH-транспорт NbtShell
  textdb_loc.py           українська мова (BMW / BMW i)
  xdrive_mode.py          xDrive mode (через SSH)
  xdrive/                 плагін iDrive + nbt_xdrive (вшиваються в exe)
  xdrive_src/             вихідники плагіна й nbt_xdrive, збирач, тести без машини
  apps_mode.py            вкладка «Додатки» (через SSH)
  plugin_ids.py           номери плагінів iDrive
  apps/                   зібрані додатки iDrive (вшиваються в exe)
  apps_src/               вихідники Fault memory, збирач, тести, образ для емулятора
  text_*.db               готові українські бази (вшиваються в exe)
  test_restart.py         тест перезавантаження NBT без машини
  build.bat               збирання exe
localization/             мовні пакети
  factory/bmw/text.db     заводська база NBT_M15392A (оригінал, 33 мови)
  scripts/                nbt_textdb.py (розпакувати / запакувати), build_textdb.py (зібрати), тести
  translation/            worklist.json, uk_idx/*.tsv (переклад)
docs/                     документація UA / EN, схеми, скриншоти
tools/                    патч Apple Music FIX невеликим скриптом, для встановлення вручну (MIT)
```

## Статус перевірки

| Частина | Статус |
|---|---|
| Відкриття SSH | ✅ перевірено на 30+ машинах |
| Apple Music FIX | ✅ перевірено на F25 X3 2016, NBT_M15392A |
| Українська мова | ✅ перевірено на BMW і BMW i із системами NBT |
| xDrive mode (через MOST) | ✅ перевірено в машині: BMW X3 F25, читання і перемикання OFF (RWD) / ON (AWD) |
| Робота через VPN з [e.d.s://remote](https://github.com/mmsa-tech/e.d.s-remote) | ✅ протестовано на реальній машині |
| Додатки: Fault memory | ⚠️ перевірено в машині тільки на двигуні N20 (BMW X3 F25); на інших двигунах не перевірено |

## Подяки

- Fault memory: Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon (GPL-3.0). Докладно: [NOTICE.md](NOTICE.md).
- [gediz/bmw-unified-db](https://github.com/gediz/bmw-unified-db): версії блоків і коди помилок, на яких побудовані тексти Fault memory (`faults.db`).
- [valinet/nbt-aacp](https://github.com/valinet/nbt-aacp): механізм плагінів iDrive (`bmw::PluginApp`).
- [SFGtoha/NBTxDrive](https://github.com/SFGtoha/NBTxDrive) (і [iDriveDeck](https://github.com/inotbarnacle/iDriveDeck)): спосіб діагностики через MOST-тунель 06.F0. Код nbt_xdrive написано заново.
- [DAviS0d/BMW-NBT-Emulator](https://github.com/DAviS0d/BMW-NBT-Emulator): емулятор NBT на ПК від [davisod](https://github.com/DAviS0d) і [JEtsKi](https://github.com/JEtsKi8271). На ньому ми перевіряємо сторінки iDrive і знімаємо скриншоти. Його коду в NBT Tool немає.
- Довідник SSH: [docs/uk/reference/ssh_unlock_spec.md](docs/uk/reference/ssh_unlock_spec.md).

---

<sub>Ліцензія GPL-3.0-only, без жодних гарантій. Програма змінює ПЗ автомобіля: користуйтеся на власний ризик,
зі стабільним живленням і тільки на своїй машині. xDrive OFF — лише трек / приватна територія.</sub>
