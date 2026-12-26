[← iPhone · Apple Music FIX](../02-apple-music-fix.md) · 🇬🇧 [English](../../en/reference/apple_music_fix.md)

# Apple Music FIX: як це працює і як встановити вручну

NBT Tool робить усе це кнопками: див. [iPhone · Apple Music FIX](../02-apple-music-fix.md). Тут пояснено причину й сам
патч і показано ті самі кроки вручну, через PuTTY і невеликий скрипт
[tools/patch_mediabt.py](../../../tools/patch_mediabt.py).

На **оригінальному BMW NBT** (F-серія, 2013–2016, QNX 6.5 на x86) iPhone, підключений по Bluetooth, з Apple Music не
продовжує те, що грало. Щоразу, коли телефон підключається (після того як машина заснула, після вимкнення й увімкнення
Bluetooth), магнітола починає з **першої пісні в медіатеці за алфавітом**, незалежно від того, що грало на телефоні.
Android-телефони, і той самий iPhone в інших машинах, такої проблеми не мають.

Тут пояснено, чому так відбувається, і є невеликий перевірений патч, після якого NBT працює з iPhone як зі звичайним
Bluetooth-плеєром, так само як з Android-телефоном.

> **Статус:** протестовано на BMW X3 F25 LCI (рестайлінг), 2016, з оригінальним NBT та iPhone 16 Pro Max, грудень 2026. Спочатку прочитай
> [застереження](#застереження).

## Чому так відбувається

У NBT є окремий режим для пристроїв Apple: **iPod через Bluetooth (iAP over Bluetooth)**.

1. Коли телефон підключається, драйвер Bluetooth-аудіо (`io-fs-media_BT`, бібліотека `/opt/conn/lib/iofs-mediabt.so`)
   описує телефон медіа-додатку. Для iPhone в описі є `<iap status="supported"/>`, для інших телефонів
   `<iap status="not_supported"/>`.
2. При `supported` медіа-додаток не використовує звичайний Bluetooth-плеєр (`/fs/avrcp0`). Він працює через штатний
   iPod-драйвер (`io-fs-media -dipod … mount=/fs/btipod`, пакет `IPOD_IAP_BT` у `/opt/mm/bin/Media.cfg`), який сам
   керує медіатекою iPhone і починає відтворення з початку списку.
3. При `not_supported` телефон є звичайним Bluetooth-плеєром (A2DP/AVRCP): магнітола просто натискає *Play*, і телефон
   продовжує з того місця, де зупинився.

Просто зупинити iPod-драйвер не допомагає: медіа-додаток усе одно бачить `iap supported`, чекає на iPod-драйвер і нічого
не грає (дзвінки при цьому працюють). Рішення треба змінювати там, де воно приймається, тобто в описі.

## Що змінює патч

У `iofs-mediabt.so` функція `readCapabilitiesFromCache` будує опис зі списку можливостей Bluetooth-стека:
`MEDIA_CAPABILITY_IAP` + `MEDIA_CAPABILITY_STATUS_SUPPORTED` перетворюється на `<iap status="supported"/>`.

Патч (57 байт у двох місцях, розмір файлу не змінюється):

- після того як ім'я можливості переведено в малі літери, якщо це рівно `iap`, перша літера стає `x`. Тоді в описі
  буде `<xap status="supported"/>`, медіа-додаток це ігнорує, і iPhone стає звичайним Bluetooth-плеєром;
- код перевірки стоїть на місці запису в лог «рядок статусу надто короткий», а такого на практиці не буває. Цей випадок
  тепер так само пропускає можливість, тільки без рядка в лозі;
- нічого іншого не змінюється: інші можливості, браузинг, дзвінки, метадані не зачіпаються.

| Зміщення | Оригінал | Патч |
|---|---|---|
| `0x65C9` (52 байти) | `52528b5508…e9e3000000` | `e912010000ff742404e8a5ddffff83c4048b4424048138696170007503c60078c3` + `cc` × 19 |
| `0x6694` (5 байт) | `e8e3dcffff` | `e835ffffff` |

| Файл | Розмір | `cksum` на NBT | SHA-256 |
|---|---|---|---|
| оригінал | 96772 | `658015005` | `0ec8c8f004cc804419ce689a3529793a2f3b41c8ccc107c700209e027c6b0652` |
| патч | 96772 | `3036674109` | `54570c11bf9435a259a3053247fb76665fe551d1f11e7e1376d7a7e865d18cd5` |

**Патчити можна тільки файл саме з такими значеннями.** На іншій версії софту NBT (I-Stufe) бібліотека може бути
іншою; скрипт таку відхилить і нічого не запише.

## Що отримуєш і що втрачаєш

- ✅ iPhone продовжує пісню, яка грала, як будь-який Bluetooth-плеєр.
- ✅ Назва, виконавець, вперед / назад з iDrive і керма, дзвінки: як і раніше.
- ❌ Нема обкладинок альбомів по Bluetooth (вони були тільки в iPod-режимі).
- ❌ Нема списків треків на приладці і перегляду медіатеки iPhone в iDrive: тільки поточний трек і вперед / назад, як
  з іншими телефонами.

Проєкти CarPlay / Android Auto, які працюють по USB, це не зачіпає.

## Що потрібно

- BMW з **оригінальним NBT** (не NBT Evo, не CIC).
- **SSH root-доступ** до NBT. З заводу він закритий, і його треба один раз відкрити. Один із методів: через
  debug-порт (UART) на платі Jacinto магнітоли,
  [інструкція](https://github.com/valinet/nbt-android-auto/blob/main/docs/SSH-ACCESS-SERIAL.md) (ми її не
  перевіряли). NBT Tool відкриває його через ENET: [SSH](../01-ssh.md).
- Ноутбук з Windows і **ENET-кабелем** (NBT відповідає на `169.254.199.99`), запалювання ввімкнене.
- [PuTTY](https://www.putty.org/) (`putty.exe` і `plink.exe`) і [Python 3](https://www.python.org/downloads/).

У шелі NBT нема `head`, `sync`, `chown` і робочих `scp`/`sftp`, тому файли нижче копіюються через `plink` і `cat`.
Ніколи не запускай на NBT `shutdown`.

У командах заміни `PASSWORD` на root-пароль свого NBT. У Windows `cmd` лапки навколо пароля залиш.

## 1. Скачати свою бібліотеку з машини

У `cmd` на ноутбуці, в теці `tools`, де лежить `patch_mediabt.py`:

```bat
"C:\Program Files\PuTTY\plink.exe" -ssh root@169.254.199.99 -pw "PASSWORD" "cat /opt/conn/lib/iofs-mediabt.so" > iofs-mediabt.so
```

## 2. Пропатчити на ноутбуці

```bat
python patch_mediabt.py iofs-mediabt.so
```

Скрипт перевірить файл, запише `iofs-mediabt-noiap.so` і перевірить результат. `iofs-mediabt.so` збережи як бекап.

## 3. Закинути в RAM і перевірити (на диску нічого не змінюється)

```bat
"C:\Program Files\PuTTY\plink.exe" -ssh root@169.254.199.99 -pw "PASSWORD" "mkdir -p /fs/ram3/noiap; cat > /fs/ram3/noiap/iofs-mediabt.so; chmod 755 /fs/ram3/noiap/iofs-mediabt.so; cksum /fs/ram3/noiap/iofs-mediabt.so" < iofs-mediabt-noiap.so
```

Має вивести `3036674109 96772`. **Вимкни Bluetooth на iPhone**, потім:

```bat
"C:\Program Files\PuTTY\plink.exe" -ssh root@169.254.199.99 -pw "PASSWORD" "export PATH=/boot/bin:/bin:/usr/bin:/opt/sys/bin LD_LIBRARY_PATH=/boot/lib:/lib:/opt/sys/lib:/opt/conn/lib:/opt/share/lib:/lib/graphics:/opt/hmi/lib; ln -sP /fs/ram3/noiap/iofs-mediabt.so /opt/conn/lib/iofs-mediabt.so; slay -f -Q io-fs-media_BT; sleep 5; pidin ar | grep io-fs-media_BT | grep -v grep || /opt/conn/bin/io-fs-media_BT -cattrs=16,maps=128,files=2k,pages=16,bundles=1,wads=0 -c meta=500k -d mediabt,verbose=5,nowplaying=1000; sleep 2; echo ---; pidin ar | grep io-fs-media_BT | grep -v grep"
```

`ln -sP` перенаправляє шлях бібліотеки на патчену копію в RAM (до наступного рестарту), і драйвер Bluetooth-аудіо
перезапускається вже з нею. Постав пісню на паузу посередині плейлиста, знову ввімкни Bluetooth і перевір, що
продовжується та сама пісня. Рестарт магнітоли скасовує тест.

## 4. Встановити назавжди

Патчений файл береться з RAM, куди його поклав крок 3. Якщо після цього магнітолу перезапускали, спочатку ще раз
виконай першу команду кроку 3 (завантаження файлу).

У PuTTY (`root@169.254.199.99`), по одному рядку:

```sh
mount -uw /fs/sda0
cd /fs/sda0/opt/conn/lib && cksum iofs-mediabt.so && cp iofs-mediabt.so iofs-mediabt.so.orig && cp /fs/ram3/noiap/iofs-mediabt.so iofs-mediabt.so.new && chmod 775 iofs-mediabt.so.new && cksum iofs-mediabt.so.orig iofs-mediabt.so.new
```

Перевір: `iofs-mediabt.so.orig` = `658015005`, `iofs-mediabt.so.new` = `3036674109`. Тільки тоді:

```sh
cd /fs/sda0/opt/conn/lib && mv -f iofs-mediabt.so.new iofs-mediabt.so && cksum iofs-mediabt.so; cd /; mount -ur /fs/sda0
```

- `mount -uw` / `mount -ur` перемикають системний розділ на запис і назад (після кожного рестарту він і так тільки для
  читання).
- У файлу є друге жорстке посилання в системі, тому він замінюється через `mv` (новий файл під цим ім'ям), а не
  перезаписується; друге ім'я зберігає оригінал.
- Оригінал лишається поруч як `iofs-mediabt.so.orig`.

Потім перезапусти магнітолу (див. [Перезапуск магнітоли](#перезапуск-магнітоли)).

## 5. Перевірка

Коли iPhone підключений по Bluetooth і грає:

```sh
cksum /opt/conn/lib/iofs-mediabt.so; qdbc -d mme 'select ccid,msid from nowplaying where ccid=1;'; qdbc -d mme 'select msid,mountpath from mediastores where available=1;'
```

Контрольна сума має бути `3036674109`, а `msid`, що грає на `ccid 1`, має відповідати `/fs/avrcp0` (не `/fs/btipod`).
iPod-драйвер усе одно знаходить iPhone (`/fs/btipod` є в списку), просто медіа-додаток ним більше не користується.

## Відкат

```sh
mount -uw /fs/sda0 && cd /fs/sda0/opt/conn/lib && cp iofs-mediabt.so.orig iofs-mediabt.so.new && chmod 775 iofs-mediabt.so.new && mv -f iofs-mediabt.so.new iofs-mediabt.so && cksum iofs-mediabt.so; cd /; mount -ur /fs/sda0
```

Має вивести `658015005`, потім [перезапусти магнітолу](#перезапуск-магнітоли). Якщо файлу `.orig` нема: `python patch_mediabt.py
iofs-mediabt-noiap.so --revert` знову робить оригінал з патченого файлу. Оновлення софту NBT (I-Stufe) теж повертає
оригінал; тоді патч треба поставити заново.

## Перезапуск магнітоли

Ніколи не використовуй на NBT `shutdown`: на деяких блоках після нього магнітола не запускалася, поки не відключили
акумулятор.

Потримай кнопку живлення iDrive приблизно 30 с або зроби reset блока з діагностики (ISTA,
Tool32 `STEUERGERAETE_RESET`, E-Sys).

## Застереження

Неофіційний проєкт, не пов'язаний з BMW AG, Harman чи Apple. Ти змінюєш свою магнітолу **на власний ризик**, без жодних
гарантій. Роби це, коли машина стоїть. У скрипті нема програм BMW чи Harman: тільки байти, які змінює патч, і він
застосовується до твого власного файлу.

## Ліцензія

[MIT](../../../tools/LICENSE) для скрипта і цієї сторінки. Решта NBT Tool під GPL-3.0.
