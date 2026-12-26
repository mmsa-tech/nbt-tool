[← xDrive mode](04-xdrive-mode.md) · **Збирання** · [Скрипти мовних пакетів →](06-language-tools.md)

# 🛠 Як зібрати

## Exe (Windows)

1. **Python 3.13** (саме 3.13). Перевірка: `py -3.13 --version`. Якщо його немає: python.org → Windows installer (64-bit), галочка «Add python.exe to PATH».
2. Покласти теку `app` у шлях без кирилиці, наприклад `C:\NBT_Tool`.
3. Двічі клацнути **`build.bat`**. Перший раз потрібен інтернет: paramiko, customtkinter і pyinstaller встановлюються в окрему теку
   `.venv`, системний Python не змінюється. Триває 1–3 хв.
4. Результат: **`dist\NBT_Tool_1.6.6.exe`** (один файл, PyInstaller onefile). У кінці bat запускає самоперевірку:

```
NBT_Tool_1.6.6.exe --selftest
→ xDrive plugin: car build | … · Ukrainian text.db: bmw/slot17=ok … · SELFTEST OK
```

> `build.bat` має бути з віндовськими закінченнями рядків (CRLF), інакше вікно закривається відразу. У репо це
> закріплено в `.gitattributes`.

## Тест без машини

Перевіряє, що після змін NBT перезавантажується через ENET лише після «так» і що ніщо не зупиняє iDrive
(з теки `app`, після першого `build.bat`; порт 6801 має бути вільний):

```
.venv\Scripts\python.exe -B test_restart.py
→ 0 failed
```

## Додаток Fault memory

Вже зібраний, лежить у `app/apps/`. Перезбирати потрібно, тільки якщо змінювався `apps_src`. На відміну від xDrive mode,
тут потрібен локальний QNX 6.5 SDK (шлях у змінній `NBT_QNX_SDK`), його в репо немає:

```
pip install ziglang==0.15.2 pillow
py -3 app\apps_src\build_all.py                                          # → app\apps\
py -3 app\apps_src\apps\fault-codes\reader\test_reader_host.py           # тест читача помилок
py -3 app\apps_src\apps\fault-codes\page\test_page_pc.py                 # тести сторінки і стирання
py -3 app\apps_src\apps\fault-codes\page\test_page_layout.py             # тест розмітки
py -3 app\test_apps_mode.py                                             # тест вкладки «Додатки»
```

## Плагін xDrive mode і nbt_xdrive

Вже зібрані, лежать у `app/xdrive/`. Перезбирати потрібно, тільки якщо змінювався `xdrive_src`:

```
pip install ziglang==0.15.2
py -3 app\xdrive_src\build_xdrive.py            # для машини → app\xdrive\
py -3 app\xdrive_src\build_xdrive.py --emulator # плагін для емулятора → xdrive_src\emulator\
python3 app/xdrive_src/build_xdrive.py --test   # Linux: ще й тести на імітації
```

QNX SDK не потрібен: код збирається freestanding, а функції libc NBT підтягує під час завантаження.
Для лінкування використовуються бібліотеки з NBT: `xdrive_src/libsys_dsi_base.so.2`, `xdrive_src/hmi-libs/*.so`.

## Мовні пакети

Див. [06-language-tools.md](06-language-tools.md). Коротко:

```
cd localization
python scripts/build_textdb.py   → build/text_uk_slot17_multi.db, build/text_uk_inplace_v3.db
```
