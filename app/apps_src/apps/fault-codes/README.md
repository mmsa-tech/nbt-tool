<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- scope, operation and build instructions for fault memory -->
# Fault memory

Open **Vehicle information → Fault memory** and select **Search for control units** once. The reader asks every
address of the unit list (`dtc-texts.txt`) through the head unit's MOST diagnostic tunnel, and the head unit (0x63)
through its local diagnostic server at 127.0.0.1:6801, and keeps the units that answered. **Read fault memory** then
reads those units. No external adapter is needed.

MMSA TECH (NBT Tool 1.5.1) changed the page from two fixed units to every unit of the car, and 1.5.2 draws its own
screens (`page/page_layout.py`): an overview of the units, one unit screen and a fault detail, each with up, down and
open buttons in the toolbar on the left, as the Sport pages have them. iDrive's own labels carry the texts; the page
draws only row frames, marks and icons. Choose a unit to see its faults, and a fault to see the description
and whether it is active. Confirmation and result of a clear stay native screens. Up to 40 units and 40 faults per unit. 1.5.5 redrew the
screens: units with faults now come first, those without any share one row, and each fault carries ACTIVE or STORED.
Descriptions come from [`texts/faults.db`](texts/README.md) by the unit's variant and the code; the detail says whether
the text belongs to this version of the unit. Press **Back** to return to the unit screen. The app reports an incomplete reply and any
faults omitted by the reader. Only an OK reply with zero faults is reported as **no pending or confirmed
faults**: the list asks for those statuses, while a clear removes every stored record, as the confirmation says.

## Clearing fault memory

Clearing affects the selected unit and erases stored faults and freeze-frame data. It cannot be undone.
A fault still present can come back on the next read. Cancel is the first choice on the confirmation screen.

**Clear now** requires a confirmation visit less than 60 seconds old and an explicit button press on that
visit. The permission is used at most once. The selected unit needs an OK read of the identified unit from
this page process that started less than five minutes ago. Engine and vehicle speed must both be zero in CDS samples at
most five seconds old, with no nonzero sample in the last ten seconds. The reader must be idle, at least
30 seconds must have passed since startup, and at least 60 seconds since any clear was started.
An unavailable speed or RPM blocks clearing. Focusing a restored result screen without a new button press
cannot launch a clear. The reader sends the clear only within two seconds of the press and while both
readings are still fresh; the page stops it at once when the engine runs, the car moves, a reading is lost or
the page closes. The reader reports the clear outcome and reads the selected unit again.

The page stops waiting for a result at 300 seconds. It keeps the reader slot occupied until the child exits
so another operation cannot overlap it. Read and clear output is published through the versioned RAM
records described in [exchange.md](exchange.md).

## Build and installation

Build the page with QNX 6.5 and the Classic HMI framework libraries.

```text
python apps/fault-codes/page/build.py --fw local/hmi-libs --out build/fault-codes/page
node manager/tools/stage_payload.js fault-codes build/fault-codes/page
```

Staging expects `build/fault-codes/reader/nbt_faults`, `apps/fault-codes/texts/dtc-texts.txt` and `faults.db`.
Tests on a Windows PC: `page/test_page_pc.py`, `page/test_page_layout.py`, `reader/test_reader_host.py`.
The Apps Manager verifies the framework symbols and installs into the `FaultCodes` plugin directory.
The page shares the startup guard used by the existing iDrive apps.

## Vehicle verification

Verify the controller's focus and Back behavior, text fit, and receipt of fresh stationary CDS samples on
the target car. A read-only session can confirm the two units' replies, returned descriptions and behavior
during contention with the Boost readers. Verifying clear acceptance and the resulting reread requires
a separate vehicle test on a unit whose fault evidence has been recorded and whose memory may be erased.
