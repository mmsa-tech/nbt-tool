# SPDX-License-Identifier: GPL-3.0-only
"""UI language for NBT Tool. Source strings are Ukrainian; English is a lookup table."""
import json
import os
from pathlib import Path

_language = "uk"

EN = {
    "Зв'язок ENET обірвався під час перемикання — фактичний режим невідомий. Перепідключи ENET і натисни «Визначити машину».":
        "The ENET link dropped during the switch — the actual mode is unknown. Reconnect ENET and press «Identify car».",
    "Помилка SSH-підключення: %s": "SSH connection error: %s",
    "SSH-з'єднання розірвано.": "The SSH connection is lost.",
    "Тайм-аут передачі даних по SSH (%d с).": "SSH upload timed out (%d s).",
    "SSH-з'єднання розірвано під час передачі.": "The SSH connection dropped during the upload.",
    "Канал SSH закрився під час передачі.": "The SSH channel closed during the upload.",
    "SSH-з'єднання розірвано під час виконання команди.": "The SSH connection dropped while the command was running.",
    "Не вдалося перевірити наявність %s (код %s).": "Could not check whether %s exists (code %s).",
    "Українська замість «Русский»": "Ukrainian instead of «Русский»",
    "Українська замість «English UK»": "Ukrainian instead of «English UK»",
    "text.db на диску: %s · %s": "text.db on disk: %s · %s",
    "ЗАВОДСЬКИЙ": "FACTORY",
    "українська ВСТАНОВЛЕНА": "Ukrainian INSTALLED",
    "ІНШИЙ / НЕВІДОМИЙ": "OTHER / UNKNOWN",
    "✔ Бекап на магнітолі (%s): заводський": "✔ Backup on the head unit (%s): factory",
    "⚠ Бекап %s є, але це НЕ заводський файл (%s)": "⚠ Backup %s exists, but it is NOT the factory file (%s)",
    "✔ Заводська копія istep на місці — відкат можливий": "✔ Factory istep copy is in place — revert is possible",
    "⚠ Правильного бекапу (заводський) на магнітолі не знайдено": "⚠ No valid (factory) backup found on the head unit",
    "⚠ Не вдалося повернути /fs/sda0 у «тільки читання». Після перезапуску магнітоли він і так буде ro.":
        "⚠ Could not remount /fs/sda0 read-only. It will be read-only again after a head-unit restart.",
    "Контрольна сума нового файлу не збігається: %s (очікувалось %s %d).":
        "Checksum of the new file does not match: %s (expected %s %d).",
    "✔ text.db замінено: %s %d": "✔ text.db replaced: %s %d",
    "Перевірка стану локалізації": "Checking the localization state",
    "1/4 Читання поточного text.db": "1/4 Reading the current text.db",
    "2/4 Резервна копія поточного text.db на ПК": "2/4 Backing up the current text.db to the PC",
    "3/4 Заміна text.db на диску NBT": "3/4 Replacing text.db on the NBT disk",
    "Бекап оригіналу на магнітолі пошкоджено (%s). Зупинено до заміни.":
        "The original backup on the head unit is damaged (%s). Stopped before replacing.",
    "✔ Заводський text.db збережено на магнітолі: %s": "✔ Factory text.db saved on the head unit: %s",
    "Поточний text.db не заводський — .orig не створюю (заводська копія в istep лишається).":
        "The current text.db is not factory — no .orig created (the factory istep copy stays).",
    "Бекап .orig уже існує на магнітолі.": "The .orig backup already exists on the head unit.",
    "Завантаження %d байт української…": "Uploading %d bytes of Ukrainian…",
    "✔ Завантажений файл перевірено: %s %d": "✔ Uploaded file verified: %s %d",
    "4/4 Готово": "4/4 Done",
    "1/3 Читання поточного text.db": "1/3 Reading the current text.db",
    "2/3 Пошук правильного бекапу": "2/3 Looking for a valid backup",
    "✔ Відкат із бекапу на магнітолі: %s": "✔ Reverting from the head-unit backup: %s",
    "✔ Відкат із заводської копії istep": "✔ Reverting from the factory istep copy",
    "3/3 Повернення заводського text.db на диск": "3/3 Restoring the factory text.db to disk",
    "✔ Заводський файл перевірено: %s %d": "✔ Factory file verified: %s %d",
    "Перезапуск HMI (HmiMain3D)": "Restarting the HMI (HmiMain3D)",
    "✔ HMI перезапущено — text.db перечитано.": "✔ HMI restarted — text.db reloaded.",
    "Натисни «Поточний драйвер»": "Press «Current driver»",
    "SSH: %s:%s · %s — налаштовується на вкладці «SSH доступ / NBT».": "SSH: %s:%s · %s — set on the «SSH access / NBT» page.",
    "дивіться журнал": "see the log",
    "SSH доступ / NBT": "SSH access / NBT",
    "ЗНАЙТИ АВТОМОБІЛЬ": "FIND CAR",
    "ПЕРЕЗАВАНТАЖИТИ NBT": "REBOOT NBT",
    "Логін": "Login",
    "Повернути сток драйвер": "Restore stock driver",
    "Drift mode (test)": "Drift mode (test)",
    "АВТОМОБІЛЬ": "CAR",
    "КЕРУВАННЯ З PC (ПРАЦЮЄ, ПОКИ ЗАПУЩЕНИЙ NBT TOOL)": "CONTROL FROM PC (WORKS WHILE NBT TOOL IS RUNNING)",
    "ВСТАНОВИТИ DRIFT MODE НА NBT": "INSTALL DRIFT MODE ON NBT",
    "Тестова функція. Кнопки в iDrive працюють лише з активним ENET: кабель в OBD або тумблер «drift arm» (резистор 510 Ом між пінами 8 і 16 OBD). Після увімкнення шлюзу треба 10–20 с.":
        "Test feature. The iDrive buttons work only with ENET active: cable in the OBD port or the drift-arm switch (510 Ω between OBD pins 8 and 16). Allow 10–20 s after the gateway wakes up.",
    "Причина: %s": "Reason: %s",
    "Перезавантаження NBT": "Rebooting the NBT",
    "Перезавантажити NBT": "Reboot NBT",
    "Перезавантажити NBT (ENET)": "Reboot NBT (ENET)",
    "NBT не перезавантажено": "The NBT was not rebooted",
    "Перезавантажити NBT зараз через ENET? Займає ~1–2 хв, музика й навігація на цей час вимкнуться.\n\nЯкщо ні — зміни з'являться, коли машина засне й прокинеться.":
        "Reboot the NBT over ENET now? Takes ~1–2 min; audio and navigation are off meanwhile.\n\nIf not, the change appears after the car has gone to sleep and woken up.",
    "Зроби це вручну: дай машині заснути або утримуй кнопку живлення iDrive ~30 с. Ніколи не використовуй на NBT команду shutdown.":
        "Do it by hand: let the car go to sleep or hold the iDrive power button ~30 s. Never use the shutdown command on the NBT.",
    "Українська встановлена (%s). З'явиться після перезавантаження NBT.":
        "Ukrainian installed (%s). It appears after the NBT is rebooted.",
    "Заводську базу повернено. З'явиться після перезавантаження NBT.":
        "Factory database restored. It appears after the NBT is rebooted.",
    "xDrive mode встановлено. Після перезавантаження NBT: Налаштування → xDrive mode.":
        "xDrive mode installed. After the NBT is rebooted: Settings → xDrive mode.",
    "xDrive mode видалено. Зникне з меню після перезавантаження NBT.":
        "xDrive mode removed. It leaves the menu after the NBT is rebooted.",
    "Видалити плагін xDrive mode з NBT?": "Remove the xDrive mode plugin from the NBT?",
    "NBT отримає по діагностиці (ENET) команду ECU Reset 11 01 (hard reset) і повністю перезавантажиться, як після відключення живлення. Займає ~1–2 хв, музика й навігація на цей час вимкнуться.\n\nПродовжити?":
        "The NBT will receive diagnostic ECU Reset 11 01 (hard reset) over ENET and fully reboot, like after a power cut. Takes ~1–2 min; audio and navigation are off meanwhile.\n\nContinue?",
    "NBT підтвердив reset (51 01) — перезавантажується. SSH і статуси перевір через 1–2 хв.":
        "NBT confirmed the reset (51 01) and is rebooting. Re-check SSH and status in 1–2 min.",
    "NBT не відповів до перезавантаження — команду надіслано, найімовірніше вже рестартує.":
        "No reply from the NBT before it went down — the command was sent, it is most likely rebooting.",
    "NBT відхилив 11 01 (%s), пробую soft reset 11 03.": "NBT rejected 11 01 (%s), trying soft reset 11 03.",
    "NBT відхилив reset: %s": "NBT rejected the reset: %s",
    "Перезавантаження…": "Rebooting…",
    "Головне меню": "Main menu",
    # tabs / header
    "SSH через ENET": "SSH over ENET",
    "iPhone · Apple Music FIX": "iPhone · Apple Music FIX",
    "Довідка": "Help",
    "Журнал": "Log",
    "Зберегти журнал": "Save log",
    "Зберегти звіт": "Save report",
    "Очистити": "Clear",
    "Текст": "Text",
    "Готово": "Done",
    "Помилка": "Error",
    "Помилка збереження": "Save failed",
    "Операція виконується": "Operation in progress",
    "Дочекайтеся завершення мережевої операції, перш ніж закривати вікно.":
        "Wait for the network operation to finish before closing the window.",
    "Перевірте параметри": "Check connection settings",
    "Некоректний IPv4 у полі «%s»": "Invalid IPv4 in %s",
    "Некоректний порт": "Invalid port",
    # tab 1
    "Пошук шлюзу ENET": "Finding ENET gateway",
    "Перевірка NBT": "Checking NBT",
    "Перевірка SSH на порту 22": "Checking SSH on port 22",
    "Відкриття SSH": "Opening SSH",
    "Закриття SSH": "Closing SSH",
    "Невідома операція": "Unknown operation",
    "Укажіть IPv4 NBT для перевірки порту": "Enter NBT IPv4 to check the port",
    "Загальне очікування не може бути коротшим за тайм-аут запиту":
        "Pending deadline must not be shorter than the request timeout",
    "Час очікування має бути числом понад 0 і не більше 300 секунд":
        "Timeout must be a number above 0 and at most 300 seconds",
    "Формат версії: BTLD_00001275_003_013_001. Укажіть свою зчитану версію":
        "Version format: BTLD_00001275_003_013_001. Use your actual version",
    "Шлюз ZGW": "ZGW gateway",
    "IPv4 ENET на ПК": "PC ENET IPv4",
    "Порожні поля заповнюються автоматично: шлюз — пошуком на всіх адаптерах, IP NBT — з блока.":
        "Empty fields are filled automatically: gateway by discovery on all adapters, NBT IP from the unit.",
    "Знайти ENET": "Find ENET",
    "Перевірити NBT": "Check NBT",
    "Порт 22": "Port 22",
    "Відкрити SSH": "Open SSH",
    "Закрити SSH": "Close SSH",
    "Параметри ▾": "Options ▾",
    "Параметри ▴": "Options ▴",
    "Відповідь, с": "Reply, s",
    "Загальне очікування, с": "Pending limit, s",
    "Очікування SSH, с": "SSH wait, s",
    "Очікуваний BTLD (необов’язково)": "Expected BTLD (optional)",
    "Операція": "Operation",
    "Компонент": "Component",
    "Номер": "Number",
    "Версія": "Version",
    "Завантажити стан…": "Load original state…",
    "Готово до перевірки": "Ready to check",
    "Не перевірено": "Not checked",
    "Потрібна перевірка": "Check required",
    "Перевірка…": "Checking…",
    "Параметри змінено": "Connection changed",
    "Параметри змінено. Повторіть перевірку цього підключення.":
        "Connection changed. Run a new check for this connection.",
    "Вхід під root автоматично не перевіряється.": "Root login is not tested automatically.",
    "Початковий стан збережеться до відкриття SSH.": "Original state will be saved before opening SSH.",
    "Почніть зі «Знайти автомобіль» або «Перевірити NBT».\nПід час запуску вікна запити автомобілю не надсилаються.":
        "Start with FIND CAR or Check NBT.\nNo vehicle requests are sent when the window opens.",
    "Операція виконується. Подробиці — у журналі.": "Operation in progress. See the log for details.",
    "Збережено: %s · %s": "Saved: %s · %s",
    "Початковий стан: %s": "Original state: %s",
    "Початковий стан NBT": "NBT original state",
    "Стан не підходить": "Invalid original state",
    "Спочатку перевірте NBT": "Check NBT first",
    "Натисніть «Перевірити NBT». Відкриття SSH потребує підтвердженого BTLD 00001275.":
        "Click Check NBT. Opening SSH requires verified BTLD 00001275.",
    "Потрібен початковий стан": "Original state required",
    "Завантажте початковий стан і натисніть «Перевірити NBT». Відновлення доступне після активації цією програмою.":
        "Load the saved original state and click Check NBT. Rollback is available for activation by this tool.",
    "Скрипт відсутній": "Script missing",
    "Розмістіть nbt_ssh_open.py поряд з інтерфейсом": "Place nbt_ssh_open.py beside the GUI",
    "Процес не повернув звіт; дивіться журнал": "Worker did not return a report; see the log",
    "BTLD 00001275 · перевірено": "BTLD 00001275 · verified",
    "SSH підтверджено": "SSH verified",
    "Не підтверджено": "Not verified",
    "Вимкнення перевірено": "SSH disabled · verified",
    "Початковий режим відновлено": "Original mode restored",
    "Debug-пакет вимкнено · Порт 22 закрито · Зв’язок із NBT підтверджено":
        "Debug package off · Port 22 closed · NBT connection verified",
    "Збережений вимкнений debug-режим відновлено. NBT підтвердив стан 00, порт 22 відхилив з’єднання.":
        "Saved debug-off state restored. NBT confirmed state 00 and port 22 refused the connection.",
    "Пошук завершено": "Discovery complete",
    "Шлюз не знайдено": "Gateway not found",
    "Знайдено шлюз: %s": "Gateway found: %s",
    "Знайдено кілька шлюзів. Виберіть потрібний у полі «Шлюз ZGW».":
        "Multiple gateways found. Select one in the ZGW gateway field.",
    "Шлюз ENET не знайдено. Перевірте підключення або вкажіть IPv4 шлюзу.":
        "ENET gateway not found. Check the connection or enter the gateway IPv4.",
    "Вхід під root не перевірено": "Root login not tested",
    "SSH уже був доступний; команди активації не надсилалися.":
        "SSH was already available; no activation commands sent.",
    "Порт 22 повернув коректний банер SSH.": "Port 22 returned a valid SSH banner.",
    "Порт 22 повернув коректний банер SSH. Діагностичну послідовність завершено.":
        "Port 22 returned a valid SSH banner. Diagnostic sequence completed.",
    "Перевірку завершено": "Check complete",
    "BTLD 00001275 перевірено. Можна натиснути «Відкрити SSH».\n":
        "BTLD 00001275 verified. You can click Open SSH.\n",
    "Підтримуваний BTLD не підтверджено. Активацію SSH заблоковано.\n":
        "Supported BTLD not verified. SSH activation is blocked.\n",
    "SSH на порту 22 не підтверджено. Активація не запитувалася.":
        "SSH on port 22 not verified. No activation requested.",
    "BTLD 00001275 перевірено. Можна натиснути «Відкрити SSH».\nSSH на порту 22 не підтверджено. Активація не запитувалася.":
        "BTLD 00001275 verified. You can click Open SSH.\nSSH on port 22 not verified. No activation requested.",
    "Підтримуваний BTLD не підтверджено. Активацію SSH заблоковано.\nSSH на порту 22 не підтверджено. Активація не запитувалася.":
        "Supported BTLD not verified. SSH activation is blocked.\nSSH on port 22 not verified. No activation requested.",
    "Зупинено": "Stopped",
    "SSH не підтверджено; дивіться журнал": "SSH not verified; see the log",
    "Стан блока міг змінитися. Збережіть журнал перед повторною спробою.":
        "HU state may have changed. Save the log before trying again.",
    "Результат: ": "Result: ",
    # tab 2
    "Встановлення Apple Music FIX": "Installing Apple Music FIX",
    "Перевірка стану Apple Music FIX": "Checking Apple Music FIX state",
    "Тест у RAM": "RAM test",
    "Відкат Apple Music FIX": "Reverting Apple Music FIX",
    "Встановити Apple Music FIX": "Install Apple Music FIX",
    "Перевірити": "Check",
    "Відкат": "Revert",
    "Порт": "Port",
    "Користувач": "User",
    "Пароль": "Password",
    "показати": "show",
    "Стан на NBT:": "State on NBT:",
    "Виконується…": "Running…",
    "Стандартні дані NBT уже введено. SSH має бути відкритий (вкладка «SSH доступ / NBT» або інший спосіб).":
        "Default NBT credentials are filled in. SSH must be open (SSH access / NBT page or another method).",
    "Натисни «Встановити Apple Music FIX» — програма все зробить сама і запише кожен крок у журнал.":
        "Click Install fix: the tool does every step itself and writes each one to the log.",
    "✔ iPhone продовжує пісню, що грала, а не першу в медіатеці\n✔ Назва, виконавець, вперед/назад з iDrive і керма, дзвінки\n✔ CarPlay / Android Auto по USB не зачіпаються":
        "✔ iPhone resumes the song that was playing, not the first in the library\n✔ Title, artist, next/previous from iDrive and wheel, calls\n✔ CarPlay / Android Auto over USB are not affected",
    "✖ Без обкладинок альбомів по Bluetooth\n✖ Без перегляду медіатеки iPhone в iDrive і на приладці\nЛише оригінальний NBT і лише відома версія файлу; інакше нічого не змінюється.":
        "✖ No album covers over Bluetooth\n✖ No iPhone library browsing in iDrive or the cluster\nOriginal NBT and the known file version only; otherwise nothing is changed.",
    "Після встановлення чи відкату перезапусти магнітолу: утримуй кнопку живлення iDrive ~30 с або reset блока з діагностики. Ніколи не використовуй на NBT команду shutdown.":
        "After installing or reverting, restart the head unit: hold the iDrive power button ~30 s or reset the unit from diagnostics. Never use the shutdown command on the NBT.",
    "Тест у RAM активний": "RAM test active",
    "Apple Music FIX встановлено": "Apple Music FIX installed",
    "Оригінал (без Apple Music FIX)": "Original (no Apple Music FIX)",
    "Невідома версія": "Unknown version",
    "Перезапусти магнітолу": "Restart the head unit",
    "Ніколи не використовуй на NBT команду shutdown.": "Never use the shutdown command on the NBT.",
    "Зупинено. Подробиці вище в журналі.": "Stopped. Details above in the log.",
    "Програма прочитає бібліотеку з NBT, збереже копію на ПК і на NBT, пропатчить, перевірить контрольні суми й замінить файл.\n\nМашина має стояти, запалювання ввімкнене, стабільне живлення.\n\nПродовжити?":
        "The tool will read the library from the NBT, keep a copy on the PC and on the NBT, patch it, verify the checksums and replace the file.\n\nCar parked, ignition on, stable power.\n\nContinue?",
    "Диск NBT не змінюється: патчена копія працює з RAM до перезапуску магнітоли.\n\nСпочатку ВИМКНИ Bluetooth на iPhone, потім натисни OK. Драйвер BT-аудіо буде перезапущено.":
        "The NBT disk is not changed: the patched copy runs from RAM until the head unit restarts.\n\nFirst TURN OFF Bluetooth on the iPhone, then click OK. The BT audio driver will be restarted.",
    "Повернути оригінальну бібліотеку на NBT?": "Put the original library back on the NBT?",
    # fix module log
    "Файл не той, що очікувався (розмір %d, sha256 %s). Нічого не записано.":
        "Not the expected file (size %d, sha256 %s). Nothing was written.",
    "Байти за зміщенням 0x%X не збігаються. Нічого не записано.":
        "Bytes at offset 0x%X do not match. Nothing was written.",
    "Перевірка результату не пройшла. Нічого не записано.": "Result check failed. Nothing was written.",
    "Підключення SSH до %s:%d як %s…": "SSH connect to %s:%d as %s…",
    "Порт %d на %s недоступний (%s). SSH відкрито? Див. вкладку «SSH доступ / NBT».":
        "Port %d on %s is not reachable (%s). Is SSH open? See the SSH access / NBT page.",
    "SSH-рукостискання не вдалося: %s": "SSH handshake failed: %s",
    "Сервер: %s · ключ %s %s": "Server: %s · key %s %s",
    "Вхід не вдався: невірний логін або пароль (%s).": "Login failed: wrong user or password (%s).",
    "Вхід виконано.": "Logged in.",
    "[отримано %d байт]": "[received %d bytes]",
    "[тайм-аут %d с]": "[timeout %d s]",
    "[код виходу %d]": "[exit code %d]",
    "Команда не виконалась (код %s): %s": "Command failed (code %s): %s",
    "Не вдалося прочитати %s: %s": "Could not read %s: %s",
    "Копію збережено на ПК: %s": "Copy saved on the PC: %s",
    "Бібліотека на диску: %d байт · sha256 %s… · %s": "Library on disk: %d bytes · sha256 %s… · %s",
    "ОРИГІНАЛ": "ORIGINAL",
    "Apple Music FIX ВСТАНОВЛЕНО": "APPLE MUSIC FIX INSTALLED",
    "НЕВІДОМА ВЕРСІЯ": "UNKNOWN VERSION",
    "Завантаження %d байт у %s…": "Uploading %d bytes to %s…",
    "Контрольна сума після завантаження не збігається: %s (очікувалось %s %d).":
        "Checksum after upload does not match: %s (expected %s %d).",
    "✔ Копія в RAM перевірена: %s %d": "✔ RAM copy verified: %s %d",
    "⚠ Не вдалося повернути /fs/sda0 у режим «тільки читання». Після перезапуску магнітоли він і так буде лише для читання.":
        "⚠ Could not remount /fs/sda0 read-only. It is read-only again after the head unit restarts anyway.",
    "Поточний файл: %s": "Current file: %s",
    "На NBT уже є %s, але це не оригінал (%s). Зупинено, нічого не змінено.":
        "%s already exists on the NBT but is not the original (%s). Stopped, nothing changed.",
    "Оригінал уже збережено раніше: %s": "Original was already saved before: %s",
    "Копія оригіналу на NBT пошкоджена (%s). Зупинено до заміни.":
        "Original copy on the NBT is damaged (%s). Stopped before replacing.",
    "✔ Оригінал збережено на NBT: %s": "✔ Original saved on the NBT: %s",
    "Новий файл на NBT не збігається (%s). Зупинено до заміни.":
        "New file on the NBT does not match (%s). Stopped before replacing.",
    "✔ Новий файл перевірено: %s %d": "✔ New file verified: %s %d",
    "Після заміни контрольна сума неочікувана: %s": "Unexpected checksum after replacing: %s",
    "✔ Файл замінено: %s %d": "✔ File replaced: %s %d",
    "Перевірка стану": "State check",
    "Активний шлях %s: %s": "Active path %s: %s",
    "Зараз активна тестова копія з RAM (до перезапуску магнітоли).":
        "The RAM test copy is active now (until the head unit restarts).",
    "Оригінал на NBT (%s): %s": "Original on the NBT (%s): %s",
    "є": "present",
    "немає": "absent",
    "Медіа-джерела (дивись: має грати /fs/avrcp0, не /fs/btipod):":
        "Media stores (look: playback should be /fs/avrcp0, not /fs/btipod):",
    "Оригінал. Apple Music FIX не встановлено.": "Original. Apple Music FIX not installed.",
    "Apple Music FIX встановлено.": "Apple Music FIX installed.",
    "Невідома версія бібліотеки: цей патч до неї не підходить.":
        "Unknown library version: this patch does not fit it.",
    "Тест у RAM активний.": "RAM test is active.",
    "1/5 Читання бібліотеки з NBT": "1/5 Reading the library from the NBT",
    "2/5 Резервна копія оригіналу на ПК": "2/5 Backing up the original on the PC",
    "3/5 Патч на ПК": "3/5 Patching on the PC",
    "4/5 Завантаження в RAM NBT і перевірка": "4/5 Uploading to NBT RAM and verifying",
    "5/5 Встановлення на диск NBT": "5/5 Installing on the NBT disk",
    "Apple Music FIX уже встановлено. Нічого не змінено.": "Apple Music FIX is already installed. Nothing changed.",
    "Невідома версія бібліотеки (інша версія ПЗ NBT?). Нічого не змінено.":
        "Unknown library version (different NBT software level?). Nothing changed.",
    "✔ Патч застосовано: 57 байт у 2 місцях, sha256 %s…": "✔ Patch applied: 57 bytes in 2 places, sha256 %s…",
    "Фінальна перевірка не пройшла: %s": "Final check failed: %s",
    "✔ Фінальна перевірка: %s %d": "✔ Final check: %s %d",
    "Apple Music FIX встановлено. Перезапусти магнітолу: утримуй кнопку живлення iDrive ~30 с.":
        "Apple Music FIX installed. Restart the head unit: hold the iDrive power button ~30 s.",
    "1/3 Читання бібліотеки з NBT": "1/3 Reading the library from the NBT",
    "Apple Music FIX уже встановлено на диск, тест не потрібен.": "Apple Music FIX is already installed on disk, no test needed.",
    "Невідома версія бібліотеки. Нічого не змінено.": "Unknown library version. Nothing changed.",
    "2/3 Патч і завантаження в RAM": "2/3 Patching and uploading to RAM",
    "3/3 Підміна шляху і перезапуск драйвера BT-аудіо": "3/3 Redirecting the path and restarting the BT audio driver",
    "Драйвер io-fs-media_BT не запущено! Перезапусти магнітолу (кнопка ~30 с).":
        "io-fs-media_BT driver is not running! Restart the head unit (button ~30 s).",
    "✔ Драйвер працює з патченою копією з RAM.": "✔ The driver runs with the patched RAM copy.",
    "Тест активний до перезапуску магнітоли. Увімкни Bluetooth на iPhone і перевір, що продовжується та сама пісня.":
        "Test active until the head unit restarts. Turn Bluetooth on the iPhone back on and check that the same song resumes.",
    "На диску вже оригінал. Нічого не змінено.": "The original is already on disk. Nothing changed.",
    "2/3 Джерело оригіналу": "2/3 Source of the original",
    "✔ Використовую збережений на NBT оригінал: %s": "✔ Using the original saved on the NBT: %s",
    "⚠ %s не є оригіналом (%s), відновлю з патченого файлу.": "⚠ %s is not the original (%s); rebuilding it from the patched file.",
    "✔ Оригінал відновлено з патченого файлу на ПК.": "✔ Original rebuilt from the patched file on the PC.",
    "3/3 Повернення оригіналу на диск NBT": "3/3 Putting the original back on the NBT disk",
    "Оригінал повернено. Перезапусти магнітолу: утримуй кнопку живлення iDrive ~30 с.":
        "Original restored. Restart the head unit: hold the iDrive power button ~30 s.",
    "Помилка: %s": "Error: %s",
    "Час: %.1f с": "Time: %.1f s",
    'ЗНАЙДЕНИЙ NBT': 'DETECTED NBT',
    'СКИНУТИ ПОЛЯ': 'RESET FIELDS',
    'Поля скинуто': 'Fields reset',
    'СТАН Apple Music FIX': 'APPLE MUSIC FIX STATE',
    'ОПЕРАЦІЇ Apple Music FIX': 'APPLE MUSIC FIX OPERATIONS',
    'Перевірити Apple Music FIX': 'Check Apple Music FIX',
    'Встановити Apple Music FIX у RAM (до перезавантаження)': 'Install Apple Music FIX in RAM (until restart)',
    'Встановлення Apple Music FIX у RAM': 'Installing Apple Music FIX in RAM',
    'Тест Apple Music FIX у RAM активний': 'Apple Music FIX RAM test active',
    'Знайдено кілька шлюзів ENET. Виберіть IP ZGW зі списку «ENET ШЛЮЗ» або введіть вручну.': 'Multiple ENET gateways found. Pick the ZGW IP from the ENET GATEWAY list or enter it manually.',
    'ЖУРНАЛ': 'LOG',
    'ЗНАЙДЕНИЙ НБТ': 'DETECTED NBT',
    'НБТ': 'NBT',
    'СТАТУС SSH': 'SSH STATE',
    'ПЕРЕВІРИТИ SSH': 'CHECK SSH',
    'ВСТАНОВИТИ Apple Music FIX (ПОСТІЙНО)': 'INSTALL APPLE MUSIC FIX (PERMANENT)',
    'Перевірити драйвер': 'Check driver',
    'Поточний драйвер': 'Current driver',
    'Тест у RAM (до перезавантаження)': 'RAM test (until restart)',
    'Повернути сток': 'Restore stock',
    'Кілька шлюзів ENET': 'Multiple ENET gateways',
    'Знайдено кілька шлюзів ENET. Виберіть IP ЗГВ зі списку «ENET ШЛЮЗ» або введіть вручну.': 'Multiple ENET gateways found. Pick the ZGW IP from the ENET GATEWAY list or enter it manually.',
    'Звіт': 'Report',
    'Зберегти': 'Save',
    'ENET ШЛЮЗ (ZGW)': 'ENET GATEWAY (ZGW)',
    'СКАНУВАТИ ENET': 'SCAN ENET',
    'ЗНАЙДЕНИЙ БЛОК': 'DETECTED HEAD UNIT',
    'БЛОК': 'HEAD UNIT',
    'ОПЕРАЦІЯ': 'OPERATION',
    'КОПІЮВАТИ SSH-ДАНІ': 'COPY SSH DETAILS',
    'ПІДКЛЮЧЕННЯ ДО NBT': 'NBT CONNECTION',
    'показати пароль': 'show password',
    'СТАН Apple Music FIXУ': 'APPLE MUSIC FIX STATE',
    'ОПЕРАЦІЇ Apple Music FIXУ': 'APPLE MUSIC FIX OPERATIONS',
    'ВСТАНОВИТИ Apple Music FIX': 'INSTALL APPLE MUSIC FIX',
    'SSH-дані скопійовано': 'SSH details copied',
    'READY · локальний режим, ліцензія блока офлайн.': 'READY · local mode, head-unit license offline.',
    "Під'єднай ENET-кабель. Почни зі «Знайти автомобіль» або введи IP шлюзу вручну.": 'Connect the ENET cable. Start with FIND CAR or enter the gateway IP manually.',
    'ЗЧИТАТИ IP NBT': 'READ NBT IP',
    'СТАН SSH': 'SSH STATE',
    'ВІДКРИТИ SSH': 'OPEN SSH',
    'SSH-дані скопійовано в буфер обміну.': 'SSH details copied to clipboard.',
    'ЖУРНАЛ ОПЕРАЦІЙ': 'OPERATION LOG',
    'Штатний broadcast ZGW, пошук на всіх адаптерах. Можна ввести IP шлюзу вручну.': 'Original ZGW broadcast, searched on all adapters. You can enter the gateway IP manually.',
    'ЗБЕРЕГТИ ЖУРНАЛ': 'SAVE LOG',
    'Телефон:': 'Phone:',
    '✔ iPhone продовжує пісню, що грала · назва, виконавець, кермо, дзвінки · CarPlay/USB не зачіпаються\n✖ без обкладинок і перегляду медіатеки по Bluetooth\nЛише оригінальний NBT і відома версія файлу. Після встановлення/відкату перезапусти магнітолу (кнопка iDrive ~30 с). Ніколи не використовуй shutdown.': '✔ iPhone resumes the song that was playing · title, artist, wheel, calls · CarPlay/USB unaffected\n✖ no album covers or library browsing over Bluetooth\nOriginal NBT and the known file version only. After install/revert restart the head unit (iDrive button ~30 s). Never use shutdown.',
    'Натисни «Зчитати IP NBT». Відкриття SSH потребує підтвердженого BTLD 00001275.': 'Click READ NBT IP. Opening SSH requires a verified BTLD 00001275.',
    'IP NBT ще невідомий. Натисни «Знайти автомобіль» або введи IP вручну.': 'NBT IP is not known yet. Click FIND CAR or enter the IP manually.',
    'Знайдено кілька шлюзів. Вибери потрібний у полі «ENET ШЛЮЗ».': 'Multiple gateways found. Pick one in the ENET GATEWAY field.',
    'Шлюз ENET не знайдено. Перевір підключення або вкажи IPv4 шлюзу.': 'ENET gateway not found. Check the connection or enter the gateway IPv4.',
    'Бекап на NBT: є ✔': 'Backup on NBT: yes ✔',
    'Бекап на NBT: немає': 'Backup on NBT: none',
    'Бекап на NBT: пошкоджений ✖': 'Backup on NBT: damaged ✖',
    'BTLD 00001275 перевірено. Можна натиснути «Відкрити SSH».': 'BTLD 00001275 verified. You can click OPEN SSH.',
    'Підтримуваний BTLD не підтверджено. Активацію SSH заблоковано.': 'Supported BTLD not verified. SSH activation is blocked.',
    'SSH закрито.': 'SSH closed.',
    'Стан SSH: %s': 'SSH state: %s',
    'Що підключено': 'Connected via',
    'Підключення телефону:': 'Phone connection:',
    'Натисни «Що підключено»': 'Click Connected via',
    'Що підключено і через що грає': 'What is connected and what is playing',
    'iPod через Bluetooth (iAP)': 'iPod over Bluetooth (iAP)',
    'Bluetooth A2DP/AVRCP (звичайний плеєр)': 'Bluetooth A2DP/AVRCP (plain player)',
    'iPod/iPhone по USB (iAP)': 'iPod/iPhone over USB (iAP)',
    'USB-накопичувач': 'USB drive',
    'CD/DVD': 'CD/DVD',
    'Жорсткий диск (музика на HDD)': 'Hard disk (music on HDD)',
    'Доступні джерела:': 'Available sources:',
    'немає (жоден пристрій не підключено або база ще не готова)': 'none (no device connected or database not ready)',
    'Зараз грає: %s (%s)': 'Now playing: %s (%s)',
    'Грає через iPod по Bluetooth (iAP): Apple Music FIX НЕ діє, iPhone почне з першої пісні.': 'Playing via iPod over Bluetooth (iAP): Apple Music FIX is NOT active, the iPhone will start from the first song.',
    'Грає через Bluetooth A2DP/AVRCP — звичайний плеєр, Apple Music FIX працює ✔': 'Playing via Bluetooth A2DP/AVRCP, plain player: Apple Music FIX works ✔',
    'Зараз грає: %s': 'Now playing: %s',
    'Грає джерело msid %s, але його шлях не знайдено (див. журнал).': 'Source msid %s is playing but its path was not found (see the log).',
    'Зараз нічого не грає.': 'Nothing is playing now.',
    'Bluetooth-аудіо підключено.': 'Bluetooth audio is connected.',
    'Журнал скопійовано': 'Log copied',
    'IP NBT ще невідомий. Натисни «Знайти автомобіль» — він визначиться автоматично.': 'NBT IP is not known yet. Click FIND CAR and it is detected automatically.',
    'Стан SSH': 'SSH state',
    'Немає відповіді': 'No answer',
    'відкрито': 'open',
    'закрито': 'closed',
    'Копіювати': 'Copy',
    'Виділити все': 'Select all',
    'Копіювати весь журнал': 'Copy whole log',
    'Шлюз знайдено — одразу зчитую IP NBT і стан SSH (тільки читання).': 'Gateway found: reading NBT IP and SSH state now (read-only).',
    'Бекап на магнітолі: є ✔': 'Backup on head unit: yes ✔',
    'Бекап на магнітолі: немає': 'Backup on head unit: none',
    'Бекап на магнітолі: пошкоджений ✖': 'Backup on head unit: damaged ✖',
    'SSH закрито. Активація не запитувалася.': 'SSH closed. No activation requested.',
    '2/3 Бекап на магнітолі': '2/3 Backup on the head unit',
    '⚠ Бекап на магнітолі (%s): є, але НЕ оригінал (%s)': '⚠ Backup on head unit (%s): present but NOT the original (%s)',
    'Бекап на магнітолі (%s): немає': 'Backup on head unit (%s): none',
    '✔ Бекап на магнітолі (%s): є, це оригінал (%s)': '✔ Backup on head unit (%s): present, original (%s)',
    '✔ Відкат з бекапу на магнітолі: %s': '✔ Reverting from the head-unit backup: %s',
    'Бекапу на магнітолі немає — відновлюю оригінал з патченого файлу на ПК.': 'No backup on the head unit: rebuilding the original from the patched file on the PC.',
    'Невідома версія бібліотеки і немає правильного бекапу на магнітолі. Нічого не змінено.': 'Unknown library version and no valid backup on the head unit. Nothing changed.',
    # tab 3 — Ukrainian localization
    "Українська мова": "Ukrainian lang",
    'ЩО ЗАМІНИТИ УКРАЇНСЬКОЮ': 'WHAT TO REPLACE WITH UKRAINIAN',
    'Українську замість «Русский» (рекомендовано)': 'Ukrainian instead of “Russian” (recommended)',
    'Українську замість «English UK»': 'Ukrainian instead of “English UK”',
    'Усі інші мови лишаються. Жертвуємо лише однією — тією, яку вибереш тут.':
        'All other languages stay. Only the one selected here is given up.',
    'Те саме підключення, що й на вкладці Apple Music FIX. Спочатку відкрий SSH на вкладці 1.':
        'Same connection as the Apple Music FIX tab. Open SSH on tab 1 first.',
    'СТАН': 'STATE',
    'ОПЕРАЦІЇ': 'OPERATIONS',
    'Перевірити стан': 'Check state',
    'Перезапустити HMI': 'Restart HMI',
    'ЗАЛИТИ УКРАЇНСЬКУ': 'FLASH UKRAINIAN',
    'Залий українську локалізацію: бекап робиться автоматично, відкат — у будь-який момент.':
        'Flash the Ukrainian localization: a backup is made automatically, revert any time.',
    'Українська встановлена': 'Ukrainian installed',
    'Заводський (сток)': 'Factory (stock)',
    'Інший text.db': 'Other text.db',
    'Бекап: заводська копія istep ✔': 'Backup: factory istep copy ✔',
    '«Русский»': '“Russian”',
    '«English UK»': '“English UK”',
    # tab 3 — action names / prompts
    'Встановлення української': 'Installing Ukrainian',
    'Перевірка локалізації': 'Checking localization',
    'Повернення заводського text.db': 'Restoring factory text.db',
    'Залити українську': 'Flash Ukrainian',
    'Програма збереже заводський text.db (на ПК і на магнітолі), завантажить українську версію, перевірить '
    'контрольні суми й замінить файл. Мова %s стане українською; решта мов лишаться.\n\nМашина має стояти, '
    'запалювання ввімкнене, стабільне живлення.\n\nПродовжити?':
        'The program backs up the factory text.db (to the PC and the head unit), uploads the Ukrainian version, '
        'checks the checksums and replaces the file. Language %s becomes Ukrainian; all other languages stay.'
        '\n\nThe car must be parked, ignition on, power stable.\n\nContinue?',
    'Повернути заводський text.db на NBT?': 'Restore the factory text.db on the NBT?',
    # tab 3 — engine messages
    'Стоїть заводський text.db.': 'The factory text.db is in place.',
    'Українська локалізація вже встановлена.': 'The Ukrainian localization is already installed.',
    'На диску інший text.db (не заводський і не з цієї програми).':
        'A different text.db is on disk (neither factory nor from this program).',
    'Українська встановлена (%s). %s Якщо не змінилось одразу — перезапусти HMI (кнопка в програмі) або магнітолу (кнопка живлення iDrive ~30 с).':
        'Ukrainian installed (%s). %s If it does not change right away, restart the HMI (button in the program) or the head unit (iDrive power button ~30 s).',
    'Відкрий Settings → Language → «Русский» — інтерфейс стане українським.':
        'Open Settings → Language → “Russian” and the interface becomes Ukrainian.',
    'Відкрий Settings → Language → «English UK» — інтерфейс стане українським.':
        'Open Settings → Language → “English UK” and the interface becomes Ukrainian.',
    'Ця локалізація вже встановлена (%s). Нічого не змінено.': 'This localization is already installed (%s). Nothing changed.',
    'На диску вже заводський text.db. Нічого не змінено.': 'The factory text.db is already on disk. Nothing changed.',
    'Заводський text.db повернено. Перезапусти HMI (кнопка в програмі) або магнітолу (кнопка живлення iDrive ~30 с).':
        'The factory text.db is restored. Restart the HMI (button in the program) or the head unit (iDrive power button ~30 s).',
    'HMI перезапущено. Перевір меню / перемкни мову в Settings → Language.':
        'HMI restarted. Check the menu or switch the language in Settings → Language.',
    'HmiMain3D не піднявся автоматично. Перезапусти магнітолу (кнопка живлення iDrive ~30 с).':
        'HmiMain3D did not come back automatically. Restart the head unit (iDrive power button ~30 s).',
    'Правильного бекапу (заводський text.db) не знайдено. Нічого не змінено.':
        'No valid backup (factory text.db) found. Nothing changed.',
    'Вбудований файл перекладу не знайдено (%s).': 'Bundled translation file not found (%s).',
    'Вбудований файл перекладу пошкоджено (%s). Нічого не надіслано.': 'Bundled translation file is damaged (%s). Nothing sent.',
    'Не вдалося прочитати text.db на магнітолі (%s).': 'Could not read text.db on the head unit (%s).',
    # ---- 1.2.0: Drift mode tab ----
    'Шлюз ZGW (DIAGADR 10) не знайдено. Ноут підключено ENET-кабелем, запалювання ввімкнене?': 'ZGW gateway (DIAGADR 10) not found. Is the laptop on the ENET cable with the ignition on?',
    'Швидкість %s км/год · %s · двигун %s': 'Speed %s km/h · %s · engine %s',
    'стан двигуна невідомий': 'engine state unknown',
    'Drift mode видалено. iDrive перезапускається без нього.': 'Drift mode removed. iDrive restarts without it.',
    'Лог плагіна — у журналі нижче.': 'The plugin log is in the journal below.',
    'ENET: %s відповів, DIAGADR %s': 'ENET: %s answered, DIAGADR %s',
    'Режим: %s': 'Mode: %s',
    'Профіль: %s · для RWD двигун %s · AWD %s (%s)': 'Profile: %s · for RWD the engine %s · AWD %s (%s)',
    'швидкість невідома': 'speed unknown',
    'машина рухається': 'the car is moving',
    'передача невідома': 'gear unknown',
    'увімкни Park': 'select Park',
    'заведи двигун': 'start the engine',
    'Машину визначено, профіль відомий. Можна встановлювати drift mode.': 'Car identified, known profile. Drift mode can be installed.',
    'Машину визначено, цей DSC ти вже перевірив раніше. Можна встановлювати.': 'Car identified; you validated this DSC before. It can be installed.',
    'Невідомий варіант DSC, але функція DBE1 є. Спершу перевір стоячи: «RWD режим (дріфт мод)», потім «AWD режим (сток)». Після успіху можна встановлювати.': 'Unknown DSC variant, but DBE1 is there. First test while stationary: "RWD mode (drift mode)", then "AWD mode (stock)". After that it can be installed.',
    'xDrive/DBE1 не знайдено: на цій машині drift mode не підтримується.': 'xDrive/DBE1 not found: drift mode is not supported on this car.',
    'На цій машині drift mode не підтримується.': 'Drift mode is not supported on this car.',
    'Цей DSC ще не перевірено. Спершу «RWD режим (дріфт мод)», потім «AWD режим (сток)».': 'This DSC is not validated yet. First "RWD mode (drift mode)", then "AWD mode (stock)".',
    'Вбудований libNbtDrift.so — не автомобільна збірка. Нічого не надіслано.': 'The bundled libNbtDrift.so is not the car build. Nothing was sent.',
    'Після встановлення файли не на місці.': 'After installing, the files are not in place.',
    'заглуши двигун': 'switch the engine off',
    'ENET: шлюз з вкладки 1: %s': 'ENET: gateway from tab 1: %s',
    'На цій машині DBE1 немає — перемикати нічого.': 'This car has no DBE1 - nothing to switch.',
    'Невідомий DSC: перемикання не підтверджено.': 'Unknown DSC: switching not confirmed.',
    'AWD повернуто, read-back підтвердив.': 'AWD restored, confirmed by read-back.',
    'Read-back не показав RWD — одразу пишу AWD назад.': 'Read-back did not show RWD - writing AWD back now.',
    'Запис прийнято, але read-back не RWD. AWD записано назад. Цей DSC так не працює.': 'Write accepted, but read-back is not RWD. AWD written back. This DSC does not work this way.',
    'AWD повернеться після циклу запалювання (вимкни й увімкни).': 'AWD returns after an ignition cycle (switch off and on).',
    'Запис прийнято, але read-back показує %s.': 'Write accepted, but read-back shows %s.',
    'Drift mode встановлено (профіль %s). Через ~30 с iDrive підніметься: Налаштування → Drift mode.': 'Drift mode installed (profile %s). iDrive is back in ~30 s: Settings > Drift mode.',
    'Папка плагіна лишилась на NBT.': 'The plugin folder is still on the NBT.',
    'Шлюз %s не приймає діагностику на порту %d (%s).': 'Gateway %s does not accept diagnostics on port %d (%s).',
    'не Park': 'not in Park',
    'заведений': 'running',
    'заглушений': 'off',
    'живим записом': 'by live write',
    'після циклу запалювання': 'after an ignition cycle',
    'SSH: %s (плагін не перевірено)': 'SSH: %s (plugin not checked)',
    'DSC відмовив: %s.': 'DSC refused: %s.',
    'RWD увімкнено, read-back підтвердив.': 'RWD engaged, confirmed by read-back.',
    'AWD повернуто. Цей DSC перевірено в обидва боки — тепер його можна встановлювати.': 'AWD restored. This DSC passed both ways - it can be installed now.',
    'Вбудований файл плагіна не знайдено (%s).': 'Bundled plugin file not found (%s).',
    'Профіль на NBT:': 'Profile on the NBT:',
    'працює': 'running',
    'RWD заблоковано: %s.': 'RWD blocked: %s.',
    'Файл %s не пройшов перевірку після завантаження (%s замість %s).': 'File %s failed the check after upload (%s instead of %s).',
    'Визначення машини': 'Identifying the car',
    'RWD режим (дріфт мод)': 'RWD mode (drift mode)',
    'AWD режим (сток)': 'AWD mode (stock)',
    'Встановлення drift mode': 'Installing drift mode',
    'Видалення drift mode': 'Removing drift mode',
    'Лог плагіна': 'Plugin log',
    'Машину не визначено': 'Car not identified',
    'Спершу відкрий SSH на вкладці 1, потім натисни «Визначити машину».': 'Open SSH on tab 1 first, then press "Identify car".',
    'ПІДКЛЮЧЕННЯ': 'CONNECTION',
    'МАШИНА': 'CAR',
    'КЕРУВАННЯ З НОУТА': 'CONTROL FROM LAPTOP',
    'ПЛАГІН НА NBT': 'PLUGIN ON THE NBT',
    'ВСТАНОВИТИ DRIFT MODE': 'INSTALL DRIFT MODE',
    'Встановити drift mode': 'Install drift mode',
    'Програма ще раз визначить машину, завантажить плагін і профіль цієї машини на NBT, перевірить контрольні суми й перезапустить iDrive.\n\nПродовжити?': "The tool identifies the car again, uploads the plugin and this car's profile to the NBT, checks the checksums and restarts iDrive.\n\nContinue?",
    'Видалити з NBT': 'Remove from NBT',
    'Видалити плагін Drift mode з NBT і перезапустити iDrive?': 'Remove the Drift mode plugin from the NBT and restart iDrive?',
    'ENET: шлюз з вкладки 1 (порожньо — знайду сам). SSH: ті самі дані, що на вкладках Apple Music FIX і Українська мова. Ноут на ENET-кабелі, запалювання ввімкнене.': 'ENET: the gateway from tab 1 (empty - found automatically). SSH: the same settings as Apple Music FIX and Ukrainian tabs. Laptop on the ENET cable, ignition on.',
    'Визначити машину': 'Identify car',
    'RWD — тільки стоячи, у Park, з потрібним для цього DSC станом двигуна. Трек / приватна територія.': 'RWD only when stationary, in Park, with the engine state this DSC needs. Track / private land.',
    'Некоректний IPv4 (шлюз на вкладці 1 або Host NBT).': 'Invalid IPv4 (gateway on tab 1 or NBT host).',
    'Вимкнути передній привід (RWD)?\n\nПрограма спершу перевірить: швидкість 0, Park, стан двигуна. Зміна поведінки машини — тільки трек / приватна територія.': 'Disable the front axle (RWD)?\n\nThe tool checks first: speed 0, Park, engine state. It changes how the car behaves - track / private land only.',
    'Невідомий DSC': 'Unknown DSC',
    'Цей варіант DSC програмі не відомий. Перемикання буде пробним: після запису програма перевірить read-back, і якщо RWD не підтвердиться — одразу запише AWD назад.\n\nПродовжити?': 'The tool does not know this DSC variant. This is a trial switch: after the write the tool checks the read-back and, if RWD is not confirmed, writes AWD back at once.\n\nContinue?',
    'Підтримується': 'Supported',
    'Підтримується (перевірено тобою)': 'Supported (validated by you)',
    'Невідомий DSC — потрібна перевірка': 'Unknown DSC - needs a test',
    'Не підтримується': 'Not supported',
    'Плагін на NBT: встановлено ✔': 'Plugin on the NBT: installed ✔',
    'Плагін на NBT: немає': 'Plugin on the NBT: none',
    'Плагін на NBT: неповний — встанови ще раз': 'Plugin on the NBT: incomplete - install again',
    'Шлюз для плагіна: %s': 'Gateway for the plugin: %s',
    'Кнопки в iDrive працюють лише з активним ENET: кабель в OBD або тумблер «drift arm» (резистор 510 Ом між пінами 8 і 16 OBD). Після увімкнення шлюзу треба 10–20 с.': 'The iDrive buttons only work with ENET active: the cable in the OBD port or a "drift arm" switch (510 Ohm resistor between OBD pins 8 and 16). The gateway needs 10-20 s after it is switched on.',
    # 1.5.0: Apps tab (apps_mode)
    'Бібліотека iDrive на NBT — не ELF x86.': 'The iDrive library on the NBT is not an x86 ELF file.',
    'Бібліотека iDrive на NBT без таблиці символів.': 'The iDrive library on the NBT has no symbol table.',
    'Вбудований список додатків не знайдено (apps/apps.json).': 'The built-in app list is missing (apps/apps.json).',
    'Вбудований файл додатка не знайдено (%s).': 'A built-in app file is missing (%s).',
    'Вбудований файл %s пошкоджено. Нічого не надіслано.': 'The built-in file %s is damaged. Nothing was sent.',
    'Не вдалося прочитати %s з NBT.': 'Could not read %s from the NBT.',
    '%s не підходить до прошивки цієї NBT: немає %d функцій iDrive (%s). Нічого не встановлено.':
        '%s does not fit this NBT software: %d iDrive functions are missing (%s). Nothing was installed.',
    '✔ %s: прошивка NBT має всі %d функції iDrive.': '✔ %s: the NBT software has all %d iDrive functions.',
    'Стан додатків прочитано.': 'App states read.',
    'Не вибрано жодного додатка.': 'No app is selected.',
    '%s: номер Etch %d уже зайнятий плагіном %s. Нічого не встановлено.': '%s: Etch id %d is already used by plugin %s. Nothing was installed.',
    'Встановлено: %s. Тепер перезавантаж NBT (кнопка вище, потрібен ENET) або заглуши машину й закрий її на 15 хв. Після старту iDrive: Інформація про авто → Fault memory.':
        'Installed: %s. Now restart the NBT (button above, needs ENET) or switch the car off and lock it for 15 min. After iDrive starts: Vehicle information → Fault memory.',
    '  таблиця двигуна: %s': '  engine table: %s',
    '  таблиця двигуна: вбудована (N55)': '  engine table: built-in (N55)',
    '✔ %s встановлено і ввімкнено.': '✔ %s installed and armed.',
    '✔ %s видалено.': '✔ %s removed.',
    'Видалено. iDrive перестане показувати сторінку після перезавантаження NBT.':
        'Removed. iDrive stops showing the page after the NBT restarts.',
    'Папка додатка лишилась на NBT.': 'The app folder is still on the NBT.',
    'Журнали додатків прочитано (%d).': 'App logs read (%d).',
    'Журналів додатків на NBT немає.': 'There are no app logs on the NBT.',
    'Стан додатків': 'App states',
    'Встановлення додатків': 'Installing apps',
    'Видалення додатків': 'Removing apps',
    'Журнали додатків': 'App logs',
    'Вибери додатки і натисни «Перевірити стан».': 'Pick the apps and press «Check state».',
    'Додатки': 'Apps',
    'ДОДАТКИ iDRIVE': 'iDRIVE APPS',
    'Двигун:': 'Engine:',
    'Вбудована таблиця (N55)': 'Built-in table (N55)',
    'ВСТАНОВИТИ ВИБРАНІ НА NBT': 'INSTALL SELECTED ON THE NBT',
    'Перезавантажити NBT (ENET)': 'Restart the NBT (ENET)',
    'Видалити вибрані': 'Remove selected',
    'Постав галочку біля потрібних додатків.': 'Tick the apps you want.',
    'Встановити додатки': 'Install apps',
    'Встановити на NBT: %s?\n\nПрограма перевірить, що прошивка NBT має всі потрібні функції iDrive, завантажить файли з перевіркою контрольних сум і ввімкне сторінки. Потім NBT треба перезавантажити. Додатки ще не перевірені в машині.':
        'Install on the NBT: %s?\n\nThe program checks that the NBT software has every iDrive function needed, uploads the files with checksum checks and arms the pages. Then the NBT has to be restarted. The apps are not yet validated in a car.',
    'Видалити додатки': 'Remove apps',
    'Видалити з NBT: %s?': 'Remove from the NBT: %s?',
    'встановлено ✔': 'installed ✔',
    'працює ✔': 'working ✔',
    'стара версія': 'old version',
    'вимкнувся сам': 'turned itself off',
    'неповний': 'incomplete',
}

HELP_UK = """СТОРІНКА «SSH ДОСТУП / NBT»
1. Під’єднай ENET, забезпеч стабільне живлення NBT, закрий сеанси E-Sys/ISTA.
2. «Знайти автомобіль», потім «Перевірити NBT». Порожні адреси заповнюються автоматично.
3. «Відкрити SSH» доступна лише після перевірки BTLD 00001275: одна спроба активації + перевірка банера SSH.
4. Відкриття використовує щойно прочитані дані й нічого не читає вдруге. SSH закривається після перезавантаження NBT.
«Знайти автомобіль» знаходить ZGW на всіх адаптерах і одразу зчитує IP NBT та стан SSH (тільки читання).
«Стан SSH» лише стукає на порт 22 і читає банер: без пароля, без команд, без діагностики.

ВКЛАДКА «iPHONE · APPLE MUSIC FIX»
Виправляє NBT, який з iPhone по Bluetooth завжди починає з першої пісні медіатеки.
• «Встановити Apple Music FIX» — усе однією кнопкою: читає iofs-mediabt.so з NBT, зберігає копію на ПК (%LOCALAPPDATA%\\NBT_SSH_GUI\\mediabt_backups) і на NBT (.orig), патчить, перевіряє контрольні суми, замінює файл і повертає розділ у режим «тільки читання».
• «Перевірити» — показує, що зараз на NBT і чи є бекап оригіналу на магнітолі.
• «Що підключено» — через що зараз грає телефон: Bluetooth A2DP/AVRCP (Apple Music FIX працює) чи iPod через Bluetooth (iAP). Тільки читання.
• «Тест у RAM» — пробний запуск без змін на диску, до перезапуску магнітоли.
• «Відкат» — повертає оригінал: спершу з бекапу на магнітолі (.orig), і лише якщо його немає — з файлу на ПК.
Після встановлення/відкату: утримуй кнопку живлення iDrive ~30 с. Ніколи не використовуй shutdown.
Патч застосовується лише до відомої версії файлу (size 96772, cksum 658015005), інакше нічого не змінюється.

Неофіційний інструмент. Зміни на власний ризик, машина має стояти."""

HELP_EN = """SSH ACCESS / NBT PAGE
1. Connect ENET, keep NBT power stable, close E-Sys/ISTA sessions.
2. FIND CAR, then Check NBT. Empty addresses are filled automatically.
3. Open SSH is available only after BTLD 00001275 is verified: one activation attempt + SSH banner check.
4. Opening uses the data just read and does not read it again. SSH closes when the NBT restarts.
FIND CAR finds the ZGW on all adapters and immediately reads the NBT IP and SSH state (read-only).
SSH state only knocks on port 22 and reads the banner: no password, no commands, no diagnostics.

iPHONE · APPLE MUSIC FIX TAB
Fixes the NBT always starting an iPhone over Bluetooth from the first song in the library.
• Install fix does everything with one click: reads iofs-mediabt.so from the NBT, keeps a copy on the PC (%LOCALAPPDATA%\\NBT_SSH_GUI\\mediabt_backups) and on the NBT (.orig), patches, verifies checksums, replaces the file and remounts the partition read-only.
• Check shows what is on the NBT now and whether the original backup is on the head unit.
• Connected via shows what the phone plays through now: Bluetooth A2DP/AVRCP (fix works) or iPod over Bluetooth (iAP). Read-only.
• RAM test is a trial run with no disk change, until the head unit restarts.
• Revert puts the original back: from the head-unit backup (.orig) first, from the PC only if it is missing.
After installing/reverting: hold the iDrive power button ~30 s. Never use shutdown.
The patch only applies to the known file version (size 96772, cksum 658015005); otherwise nothing changes.

Unofficial tool. Changes at your own risk, with the car parked."""


def language():
    return _language


def set_language(value):
    global _language
    _language = value if value in ("en", "uk") else "uk"


EN.update({
    "BMW або BMW i визначається автоматично. Якщо на NBT є обидві бази, програма спитає, яку змінити.":
        "BMW or BMW i is detected automatically. If the NBT has both databases, the program asks which one to change.",
    "Програма перевірить базу й заводську копію, збереже поточний text.db на ПК "
    "і замінить файл після перевірки. Мова %s стане українською; решта мов лишаться.\n\n"
    "Машина має стояти, запалювання ввімкнене, стабільне живлення.\n\nПродовжити?":
        "The program will check the database and factory backup, save the current text.db to the PC, "
        "and replace it after verification. %s will become Ukrainian. Other languages remain.\n\n"
        "Keep the car stationary with ignition on and stable power.\n\nContinue?",
    "Визначено %s.": "Detected %s.",
    "Ця локалізація вже встановлена.": "This localization is already installed.",
    # 1.4.0 xDrive mode
    '%s об/хв': '%s rpm',
    '%s увімкнено, read-back підтвердив.': '%s engaged, read-back confirmed.',
    'DSC відмовив (%s).': 'The DSC refused (%s).',
    'DSC не відповів на запис. Натисни «Визначити машину», щоб побачити режим.': 'The DSC did not answer the write. Press «Identify car» to see the mode.',
    'DSC прийняв запис, але read-back показує інший режим. Перевір ще раз «Визначити машину».': 'The DSC accepted the write, but the read-back shows another mode. Check again with «Identify car».',
    'NBT не бачить діагностичного каналу MOST. Увімкни запалювання і спробуй ще раз.': 'The NBT sees no MOST diagnosis channel. Switch the ignition on and try again.',
    'NBT перед записом сама перевіряє: машина в списку перевірених, 0 км/год, P, двигун працює. Після запису режим читається назад.': 'Before writing, the NBT itself checks: car on the verified list, 0 km/h, P, engine running. After the write the mode is read back.',
    'nbt_xdrive не встиг за 25 с: блоки відповідають надто повільно.': 'nbt_xdrive ran out of time (25 s): the control units answer too slowly.',
    'nbt_xdrive не відповів за %d с.': 'nbt_xdrive did not answer within %d s.',
    'nbt_xdrive не запустився на NBT (код %s).': 'nbt_xdrive did not start on the NBT (code %s).',
    'Інша перевірка вже йде (кнопка в iDrive?). Спробуй за кілька секунд.': 'Another check is running (a button in iDrive?). Try again in a few seconds.',
    'Блок DSC / LMV / EGS не відповів: xDrive тут не визначено.': 'The DSC / LMV / EGS did not answer: xDrive is not identified here.',
    'Блоки не відповіли': 'Control units did not answer',
    'Блоки не відповіли — встановлення зупинено.': 'The control units did not answer — installation stopped.',
    'Блоки прочитано, але такої комбінації DSC / LMV / EGS немає в списку перевірених: перемикання заблоковано. Надішли ці три номери, щоб додати машину.': 'Control units read, but this DSC / LMV / EGS combination is not on the verified list: switching is blocked. Send these three numbers to have the car added.',
    'ВСТАНОВИТИ XDRIVE MODE НА NBT': 'INSTALL XDRIVE MODE ON THE NBT',
    'Вбудований libNbtXdMode.so — не автомобільна збірка. Нічого не надіслано.': 'The embedded libNbtXdMode.so is not the car build. Nothing was sent.',
    'Вбудований файл xDrive mode не знайдено (%s).': 'Embedded xDrive mode file not found (%s).',
    'Видалення xDrive mode': 'Removing xDrive mode',
    'Вимкнути передній привід (xDrive OFF)?\n\nNBT спершу перевірить: машина в списку перевірених, швидкість 0, P, двигун працює. Зміна поведінки машини — тільки трек / приватна територія. Можливі попередження DSC на приладці.': 'Switch the front axle off (xDrive OFF)?\n\nThe NBT checks first: car on the verified list, speed 0, P, engine running. The car will behave differently — track / private ground only. DSC warnings may show on the cluster.',
    'Встановити xDrive mode': 'Install xDrive mode',
    'Встановлення xDrive mode': 'Installing xDrive mode',
    'Заблоковано: %s.': 'Blocked: %s.',
    'Машина в списку перевірених. Можна встановлювати xDrive mode і перемикати.': 'The car is on the verified list. xDrive mode can be installed and switched.',
    'Машина вже в режимі %s.': 'The car is already in %s.',
    'Машина зараз в RWD. Спершу «xDrive ON (AWD)», потім видаляй.': 'The car is in RWD now. First «xDrive ON (AWD)», then remove.',
    'Машина зараз в RWD. Спершу «xDrive ON (AWD)», потім встановлюй.': 'The car is in RWD now. First «xDrive ON (AWD)», then install.',
    'Машини немає в списку перевірених: у меню буде тільки читання.': 'The car is not on the verified list: the menu will be read only.',
    'На NBT ще стоїть старий плагін NbtDrift — «Встановити» його прибере.': 'The old NbtDrift plugin is still on the NBT — «Install» removes it.',
    'Некоректний IPv4 (Host NBT).': 'Invalid IPv4 (NBT host).',
    "Немає зв'язку з машиною": 'No link to the car',
    'Нічого не встановлено.': 'Nothing was installed.',
    'ПЕРЕМИКАННЯ З PC (ЧЕРЕЗ NBT ПО SSH)': 'SWITCHING FROM THE PC (THROUGH THE NBT OVER SSH)',
    'Перемикання йде через саму NBT (MOST), без ENET і без заглушки в OBD. Тільки стоячи, у P, із заведеним двигуном. Трек / приватна територія.': 'Switching goes through the NBT itself (MOST), without ENET and without an OBD plug. Only standing still, in P, with the engine running. Track / private ground only.',
    'Програма прочитає блоки машини через NBT, завантажить плагін на NBT, перевірить контрольні суми, прибере старий Drift mode і запропонує перезавантажити NBT.\n\nПродовжити?': 'The tool reads the car through the NBT, uploads the plugin to the NBT, verifies the checksums, removes the old Drift mode and offers to reboot the NBT.\n\nContinue?',
    'Профіль: %s': 'Profile: %s',
    'Режим: %s  (DSC %s, LMV %s)': 'Mode: %s  (DSC %s, LMV %s)',
    'Старий плагін NbtDrift видалено.': 'Old NbtDrift plugin removed.',
    'Тільки читання — машини немає в списку': 'Read only — car not on the list',
    'Швидкість %s км/год · селектор %s · двигун %s': 'Speed %s km/h · selector %s · engine %s',
    'блок DSC / LMV / EGS не відповів': 'the DSC / LMV / EGS did not answer',
    'блок не відповів': 'a control unit did not answer',
    'дані прийшли надто повільно, спробуй ще раз': 'readings came too slowly, try again',
    'машина зараз не в AWD': 'the car is not in AWD now',
    'не P': 'not P',
    'невідомий': 'unknown',
    'невідомо': 'unknown',
    'немає в списку перевірених (тільки читання)': 'not on the verified list (read only)',
    'положення селектора невідоме': 'selector position unknown',
    'поточний режим невідомий': 'current mode unknown',
    'увімкни P': 'select P',
    'цієї машини немає в списку перевірених': 'this car is not on the verified list',
})


def T(text):
    if not isinstance(text, str) or _language == "uk":
        return text
    if text in EN:
        return EN[text]
    if text.endswith("…") and text[:-1] in EN:          # progress form: "<action>…"
        return EN[text[:-1]] + "…"
    return text


def HELP():
    return HELP_UK if _language == "uk" else HELP_EN


def preferences_path():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NBT_SSH_GUI" / "ui_tool.json"


def system_language():
    """'uk' when the Windows display language is Ukrainian, otherwise 'en'."""
    try:
        import ctypes
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "uk" if (lang_id & 0x3FF) == 0x22 else "en"
    except Exception:
        import locale
        name = (locale.getlocale()[0] or os.environ.get("LANG", "")).lower()
        return "uk" if name.startswith(("uk", "ukrainian")) else "en"


def load_language():
    """Since 1.3.1 the start language follows Windows (Ukrainian -> UA, anything else -> EN);
    the UA / EN switch in the window works for the current session."""
    return system_language()


def save_language(value):
    path = preferences_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"language": value}) + "\n", encoding="utf-8")
    os.replace(temporary, path)

# Apps tab: room on the NBT (1.5.3)
EN.update({
    'КБ': 'KB',
    ' (чужий)': ' (not ours)',
    'Плагіни на NBT: %s': 'Plugins on the NBT: %s',
    "Оперативна пам'ять NBT: вільно %d МБ з %d МБ.": 'NBT memory: %d MB free of %d MB.',
    '⚠ Не вдалося прочитати вільне місце на NBT (df). Перевірку місця пропущено.':
        '⚠ Could not read the free space on the NBT (df). The space check was skipped.',
    'Місце для додатків iDrive: вільно %.1f МБ з %.1f МБ; /fs/ram3: вільно %.1f МБ.':
        'Room for iDrive apps: %.1f MB free of %.1f MB; /fs/ram3: %.1f MB free.',
    'На NBT замало місця: після встановлення лишиться %.1f МБ, а треба щонайменше %d МБ запасу. Нічого не встановлено.':
        'Not enough room on the NBT: %.1f MB would be left after the install, at least %d MB must stay free. '
        'Nothing was installed.',
    '✔ Місця досить: після встановлення лишиться %.1f МБ.': '✔ Enough room: %.1f MB stays free after the install.',
})

# Work through e.d.s://remote (1.6.2)
EN.update({
    'Через VPN': 'Over VPN',
    'працює лише з e.d.s://remote': 'works only with e.d.s://remote',
    '  ПРАЦЮЮ ЧЕРЕЗ VPN · %s  ': '  WORKING OVER VPN · %s  ',
    'через VPN, справжня адреса NBT %s': 'over VPN, real NBT address %s',
    '«Через VPN» увімкнено.': '"Over VPN" is on.',
    '«Через VPN» вимкнено.': '"Over VPN" is off.',
    'Машина підключена до іншого ПК: галочку «Через VPN» увімкнено.':
        'The car is connected to another PC: "Over VPN" was turned on.',
    'Машина підключена кабелем до цього ПК: галочку «Через VPN» знято.':
        'The car is on a cable to this PC: "Over VPN" was turned off.',
    'Ти працюєш через VPN, а файл великий. Надійніше робити це з кабелем біля машини. '
    'Якщо продовжуєш, не вимикай VPN і не закривай програму до кінця.':
        'You are working over a VPN and the file is large. A cable at the car is more reliable. '
        'If you go on, keep the VPN and this program running until the end.',
    'Впиши адресу ПК біля машини в поле «ENET ШЛЮЗ»: її показує e.d.s://remote.':
        'Type the address of the PC at the car into "ENET GATEWAY": e.d.s://remote shows it.',
    'Машину через VPN не знайдено. Впиши в поле «ENET ШЛЮЗ» адресу, яку показує e.d.s://remote, '
    'і натисни «Зчитати IP NBT».':
        'No car was found over the VPN. Type the address that e.d.s://remote shows into "ENET GATEWAY" '
        'and press READ NBT IP.',
    'Якщо машина підключена до іншого ПК, постав галочку «Через VPN».':
        'If the car is connected to another PC, tick "Over VPN".',
    'За адресою шлюзу немає e.d.s://remote, тому SSH до NBT звідси недоступний. Запусти e.d.s://remote '
    'на ПК біля машини, натисни там «Запустити прокид портів» і повтори пошук.':
        'There is no e.d.s://remote at the gateway address, so SSH to the NBT cannot be reached from here. '
        'Start e.d.s://remote on the PC at the car, press "Start port forwarding" there and search again.',
    'NBT з цього ПК недоступна. Якщо машина підключена до іншого ПК, постав галочку «Через VPN».':
        'The NBT cannot be reached from this PC. If the car is connected to another PC, tick "Over VPN".',
    'Діагностика працює, але порт 22 NBT не відповідає навіть біля машини. Перевір там IP '
    'магнітоли в e.d.s://remote або зачекай, поки NBT завантажиться.':
        'Diagnostics work, but port 22 of the NBT does not answer even at the car. Check the head unit IP '
        'in e.d.s://remote there, or wait until the NBT has started.',
    'BTLD 00001275 перевірено, але порт 22 NBT не відповідає. Перевір кабель ENET і повтори перевірку.':
        'BTLD 00001275 is verified, but port 22 of the NBT does not answer. Check the ENET cable and check again.',
    "До машини вже підключений інший ПК. Закрий там програму діагностики, зачекай 10 с і спробуй ще раз.":
        "Another PC is already connected to the car. Close the diagnostic program there, wait 10 s and try "
        "again.",
    "Програма e.d.s://remote іншої версії, вони не сумісні. Онови обидві.":
        "e.d.s://remote is of another version: the two programs do not match. Update both.",
    "e.d.s://remote не бачить BMW F-серії. Перевір кабель і запалювання біля машини.":
        "e.d.s://remote sees no BMW F-series car. Check the cable and the ignition at the car.",
    "e.d.s://remote не знає IP магнітоли, тому порт 22 не передається. Зупини там прокид портів, натисни "
    "«Знайти автомобіль» і запусти його знову.":
        "e.d.s://remote does not know the head unit IP, so port 22 is not forwarded. Stop port forwarding "
        "there, press \"Find vehicle\" and start it again.",
    "e.d.s://remote веде не на ту магнітолу. Зупини там прокид портів, впиши IP магнітоли %s і запусти "
    "знову.":
        "e.d.s://remote leads to another head unit. Stop port forwarding there, enter the head unit IP %s "
        "and start it again.",
})
# Own windows, SSH and car link warnings (1.6.2)
EN.update({
    "SSH закритий":
        "SSH is closed",
    "SSH закритий. Перевір SSH та відкрий його заново на вкладці «SSH доступ / NBT».\n\nSSH закривається після кожного перезавантаження NBT.":
        "SSH is closed. Check SSH and open it again on the \"SSH access / NBT\" tab.\n\nSSH closes after every NBT reboot.",
    "NBT не відповідає":
        "The NBT does not answer",
    "Автомобіль на зв'язку, але NBT не відповідає. Якщо вона щойно перезавантажилась, зачекай 1–2 хвилини, потім відкрий SSH заново.":
        "The car is connected, but the NBT does not answer. If it has just rebooted, wait 1–2 minutes, then open SSH again.",
    "Не знайдено автомобіль":
        "Car not found",
    "Перевір ENET-кабель та з'єднання з автомобілем. Запалювання має бути ввімкнене.":
        "Check the ENET cable and the connection to the car. The ignition must be on.",
    "ПК біля машини не відповідає. Перевір VPN і що там запущено e.d.s://remote, а також ENET-кабель та з'єднання з автомобілем.":
        "The PC at the car does not answer. Check the VPN and that e.d.s://remote is running there, and also the ENET cable and the connection to the car.",
    "Після перезавантаження SSH закриється. Щоб знову працювати з NBT, відкрий його заново на вкладці «SSH доступ / NBT».":
        "SSH closes after the reboot. To work with the NBT again, open it again on the \"SSH access / NBT\" tab.",
    "SSH відкрито":
        "SSH is open",
    "SSH відкрито до перезавантаження NBT.\n\nПісля кожного перезавантаження його потрібно відкривати заново.":
        "SSH is open until the NBT reboots.\n\nAfter every reboot it has to be opened again.",
    "Вкладка SSH":
        "SSH tab",
    "Закрити":
        "Close",
    "Зрозуміло":
        "OK",
    "Продовжити":
        "Continue",
    "Скасувати":
        "Cancel",
    "Встановити":
        "Install",
    "Видалити":
        "Remove",
    "Повернути":
        "Restore",
    "Вимкнути":
        "Switch off",
    "Перезавантажити":
        "Reboot",
    "Пізніше":
        "Later",
    "Чекаю %d с, поки NBT запише зміни на диск…":
        "Waiting %d s for the NBT to write the changes to its disk…",
    "Файл %s після встановлення не збігається. Встанови ще раз.":
        "File %s does not match after the installation. Install again.",
    "Машина в RWD або режим невідомий (DSC %s). Спершу заведи двигун і натисни «xDrive ON (AWD)», потім встановлюй.":
        "The car is in RWD or the mode is unknown (DSC %s). Start the engine and press «xDrive ON (AWD)» first, then install.",
    "Машина в RWD або режим невідомий (DSC %s). Спершу заведи двигун і натисни «xDrive ON (AWD)», потім видаляй.":
        "The car is in RWD or the mode is unknown (DSC %s). Start the engine and press «xDrive ON (AWD)» first, then remove.",
    "Apple Music FIX встановлено. Запрацює після перезавантаження NBT.":
        "Apple Music FIX is installed. It works after an NBT reboot.",
    "Оригінал повернено. Запрацює після перезавантаження NBT.":
        "The original is back. It works after an NBT reboot.",
    "Встановлено: %s. З'явиться після перезавантаження NBT: Інформація про авто → Fault memory.":
        "Installed: %s. It appears after an NBT reboot: Vehicle information → Fault memory.",
    "Диск NBT не змінюється: патчена копія працює з RAM до перезапуску магнітоли.\n\nСпочатку ВИМКНИ Bluetooth на iPhone, потім натисни «Встановити». Драйвер BT-аудіо буде перезапущено.":
        "The NBT disk is not changed: the patched copy runs from RAM until the head unit restarts.\n\nFirst TURN OFF Bluetooth on the iPhone, then press \"Install\". The BT audio driver will be restarted.",
})

# Plugin ids (1.6.3)
EN.update({
    "Номери плагінів":
        "Plugin ids",
    "Не вдалося прочитати номери плагінів на NBT.":
        "Could not read the plugin ids on the NBT.",
    "Номери плагінів на NBT:":
        "Plugin ids on the NBT:",
    "  плагінів немає":
        "  no plugins",
    " (штатний BMW)":
        " (stock BMW)",
    "  Номер %d мають одразу: %s. NBT це не заважає.":
        "  Id %d is used by several plugins: %s. The NBT does not mind.",
    "Вільні номери для нових додатків: %s і далі.":
        "Free ids for new apps: %s and up.",
    "Зайняті номери: %s. Вільні: %s і далі.":
        "Taken ids: %s. Free: %s and up.",
    "✔ %s: номер %d не зайнятий іншим плагіном.":
        "✔ %s: id %d is not used by another plugin.",
    "⚠ Номер %d уже має плагін %s. NBT це не заважає, встановлення триває.":
        "⚠ Id %d is already used by plugin %s. The NBT does not mind, the installation goes on.",
})

# Several text databases on one NBT (1.6.4)
EN.update({
    "На NBT кілька баз text.db. Вибери, яку змінювати.":
        "The NBT has several text.db databases. Pick the one to change.",
    "На NBT кілька баз text.db. Перед записом програма спитає, яку змінювати.":
        "The NBT has several text.db databases. The program asks which one to change before it writes.",
    "Вибраної бази вже немає або вона невідома. Нічого не змінено.":
        "The picked database is gone or unknown. Nothing changed.",
    "Вибрана база: %s": "Picked database: %s",
    "українська": "Ukrainian",
    "заводська": "factory",
    "невідома, змінювати не можна": "unknown, cannot be changed",
    "iDrive, ймовірно, читає цю": "iDrive probably reads this one",
    "На NBT кілька баз": "Several databases on the NBT",
    "На NBT кілька баз text.db. Українську покаже лише та, яку читає iDrive цієї машини: BMW бере bmw, "
    "BMW i бере bmwi. Зміниться тільки вибрана база.":
        "The NBT has several text.db databases. Ukrainian shows only from the one this car's iDrive reads: "
        "a BMW takes bmw, a BMW i takes bmwi. Only the picked database changes.",
    "Яку з них читає iDrive, визначити не вдалося.": "Could not tell which one iDrive reads.",
    "Яку базу змінити?": "Which database to change?",
    "Базу не вибрано. Нічого не змінено.": "No database picked. Nothing changed.",
})

# Save the NBT's text databases to the desktop (1.6.5)
EN.update({
    "Переклад із попередньої версії. Щоб оновити, натисни «ЗАЛИТИ УКРАЇНСЬКУ».":
        "The translation is from an earlier version. Press “FLASH UKRAINIAN” to update it.",
    "Зберегти базу на робочий стіл": "Save the database to the desktop",
    "Збереження бази на робочий стіл": "Saving the database to the desktop",
    "Її можна зберегти кнопкою «Зберегти базу на робочий стіл».":
        "“Save the database to the desktop” keeps a copy of it.",
    "На NBT не знайдено жодного text.db.": "No text.db was found on the NBT.",
    "Копіюю %s (%.1f МБ)…": "Copying %s (%.1f MB)…",
    "Копія %s не збіглася з файлом на NBT. Спробуй ще раз.": "The copy of %s differs from the file on the NBT. Try again.",
    "Копія на ПК не пройшла перевірку: %s": "The copy on the PC failed its check: %s",
    "Збережено баз: %d. Архів на робочому столі: %s": "Databases saved: %d. Archive on the desktop: %s",
})
