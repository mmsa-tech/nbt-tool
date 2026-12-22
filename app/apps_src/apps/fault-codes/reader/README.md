<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- operation, limits and result states of the fault memory reader -->

# Fault memory reader

The iDrive page runs one `nbt_faults` process per operation. The command line, volatile result and progress paths,
and file grammar are defined in [exchange.md](../exchange.md) and [ram_files.h](../ram_files.h). The text file
`dtc-texts.txt` belongs next to the executable in the installed app folder.

| Unit | Diagnostic transport |
| --- | --- |
| `63`, NBT head unit | Local HSFZ on TCP `127.0.0.1:6801`, tester address `F4` |
| `12`, engine electronics | MOST route `06/F0/050`, routine `0F0B` using the same DSI client as the Boost readers |

A read asks NBT first, closes its TCP connection, then asks the engine electronics. For each unit the reader sends
`22 F1 50` for the diagnostic index and `19 02 0C` for pending or confirmed faults. Clearing sends one
`14 FF FF FF` to the selected unit, followed by those same identification and fault requests. A refusal or
missing clear response still leads to a reread where the transport and time limit allow it. A positive `54`
confirms acceptance of the clear. The reread reports any faults the unit currently returns.

The reader accepts only these two unit addresses. It uses physical addressing and sends only the services above.
Clearing can erase freeze-frame data along with fault codes. A missing clear acknowledgement leaves the result
of the clear unknown. Record diagnostic evidence before clearing.

## Limits

- One request at a time, with at least 250 ms between the end of one exchange and the start of the next.
- The DME path holds the shared Boost lock from before MOST registration until process exit. The reader retries
  a contended lock every 500 ms for up to 25 seconds, subject to the operation deadline. A clear tries once.
- The MOST registration and route limit is five seconds. The HSFZ connect limit is one second. Both transports
  wait up to two seconds for the initial reply. The first valid `7F <service> 78` grants up to five seconds
  to finish the exchange. Repeated pending replies leave that deadline fixed.
- Read has a 60-second budget and clear has a 30-second budget. A clear send must start within two seconds.
  A separate watchdog attempts to publish a timeout result before the process is forced to exit at 90 seconds.
- Up to 64 fault lines per unit are published. Within the 4 KiB receive limits, `more` counts the complete
  additional records. A cut reply can leave the actual total unknown.
- The reader retains the UDS status byte as received. A text is looked up in this order: `faults.db` by the unit's
  diagnostic index and the code, our own `C` lines of `dtc-texts.txt` by address and code, `faults.db` by address and
  code. The last two are reported as `near`. `faults.db` is searched in place and never loaded into memory; a file
  of another size than its header says is not used. Missing text is empty. The limit is 160 bytes.

## Results

| Unit state | Meaning |
| --- | --- |
| `ok` | Complete, validated fault response. A count of zero means the unit reported no matching faults. |
| `no-reply` | No terminal unit reply, including an unavailable transport or an expired pending wait. |
| `refused-XX` | The unit sent negative response code `XX`. |
| `incomplete` | A reply was cut or malformed, or the MOST routine refused the fault request. |
| `busy` | The shared MOST lock remained held until the lock deadline. |

An incomplete list retains complete fault records from a validated prefix. A damaged identification reply also
marks the unit incomplete. The diagnostic index is the first three data bytes of a valid `62 F1 50` reply, as
six hex digits. It is shown as `-` when identification is unavailable. The reader log distinguishes a MOST
routine refusal (`routine-refused-XX`) from a unit refusal (`refused-XX`).

| Clear outcome | Meaning |
| --- | --- |
| `cleared` | The unit returned a valid positive clear response. |
| `refused-XX` | The unit refused the clear with negative response code `XX`. |
| `unknown` | The clear may have reached the unit without a definitive reply. |
| `blocked-busy` | The reader could not take the shared MOST lock. |
| `blocked-link` | The transport could not complete the clear exchange. |
| `blocked-routine-XX` | The MOST routine refused the clear with outer response code `XX`. |
| `blocked-late` | The send window expired before the request was sent. |

`end done` means the operation finished processing its unit outcomes. `end busy` means the MOST lock timed out.
`end failed unit` means the clear target was invalid. `end failed timeout` means the operation exceeded its
budget. `end failed local` means reader setup failed. The log rolls over at 64 KiB and contains only monotonic
milliseconds, operation ID, unit, service, elapsed milliseconds, reply length and outcome.

## Build and vehicle verification

Run `python apps/fault-codes/reader/build.py` from the repository root with QNX SDP 6.5 installed. The binary
is written to `build/fault-codes/reader/nbt_faults` and uses the head unit's runtime libraries, including
`libsocket.so.3` on the HMI library path. Run `sh /src/apps/fault-codes/reader/test_host.sh` in the
`qnx-open-host` container with the worktree mounted at `/src`.

Vehicle verification is needed to establish whether this DME accepts services `19` and `14` through routine
`0F0B`, the size and segmentation of its replies, and whether this NBT answers on loopback port 6801. Verify
both read paths before attempting an explicitly approved clear on a selected unit.

## Attribution and licenses

Based on NBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon. The MOST registry and route checks
follow [Performance](../../boost-sport/reader/route.hpp). The reader uses the repository's PolyForm Noncommercial
MOST/DSI client. See the [repository notice](../../../NOTICE.md#nbt-id4-apps-parts) for the combined binary terms.

The HSFZ framing follows biofotis's GPL-3.0-only
[`src/idrive/dtc/nbt_dtc.c`](https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/src/idrive/dtc/nbt_dtc.c),
lines 36 and 60–134. The three-byte diagnostic index follows lines 509–514 and 549–554. The dictionary is an unchanged
copy of [`src/idrive/dtc/dtc-own-texts.txt`][dictionary],
under GPL-3.0-only. Copyright JayJay3071 and the NBT Android Auto contributors, with the additional permission
described in the [upstream notice](https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/NOTICE.md).

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)

[dictionary]: https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/src/idrive/dtc/dtc-own-texts.txt
