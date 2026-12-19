# BMW NBT / NBT EVO — SSH unlock mechanism over ENET (diagnostic)

**Purpose of this document.** A complete description of how the SSH service is enabled on a BMW NBT (and NBT EVO) head unit over the local ENET diagnostic channel: transport, the UDS command sequence, the security-key algorithm, and the embedded constants. The document is self-contained — it can be handed to another AI as a specification.

> **Verification status.**
> - **NBT (BTLD `00001275`)** — the key algorithm is **verified byte-for-byte** against a real Wireshark capture (see Section 8). High confidence.
> - **NBT EVO (BTLD `00001FFD`)** — the structure and constants are taken from the stock tool (same scheme, different key pair and length). **Not verified on hardware** — treat as an unverified hypothesis until validated against an EVO capture.
>
> This document describes **only opening/closing SSH**. It contains and describes no destructive operations (drive partition/format).

---

## 1. Overview

Opening SSH is a sequence of standard diagnostic requests (UDS) to the head unit through the ENET gateway (ZGW), passing a "local security level 5": the unit returns a seed, the client computes a response with the manufacturer's private key (embedded in the stock tool) and sends it back, after which a separate routine brings up the SSH service. Login afterwards is ordinary SSH `root@22`.

Short cycle:

```
discovery(UDP 6811) -> connect(TCP 6801)
 -> identify (22 F1 01)         # detect NBT vs NBT EVO
 -> read HU IP (22 17 2A)       # head-unit IP
 -> 10 03                        # extended diagnostic session
 -> 31 01 FD 2E FF FF FF FF      # request challenge -> seed (8 bytes)
 -> key = f(seed, generation)    # MD5 + RSA modpow (Sections 6-7)
 -> 31 01 FD 2F 00 00 00 <wc> + key   # send response
 -> 31 01 FD AC                  # open the SSH service
 -> SSH root@22                  # (verify the port actually opened)
close: 31 03 A0 B0
```

---

## 2. Transport — HSFZ over ENET

HSFZ = BMW High-Speed Fahrzeug-Zugang (diagnostics over Ethernet).

### 2.1 Gateway discovery
- **UDP broadcast** to port **6811**.
- Request frame: `00 00 00 00 00 11` — payload length = 0, **control word = `0x0011`** (identification).
- Gateway reply (UDP 6811): `00 00 00 32 00 11` + an ASCII string of the form
  `DIAGADR10` `BMWMAC<...>` `BMWVIN<17-char VIN>`.
- **Important (bug in some tools):** the broadcast must be sent **from every** local IPv4 interface separately (bind to the adapter IP + per-interface broadcast address). If you send a single socket to `0.0.0.0`/`255.255.255.255`, the OS emits it only through the default-route interface, and with several NICs the ENET adapter is missed → "gateway not found". The alternative to discovery is to enter the gateway IP manually.

### 2.2 Data channel
- **TCP**, port **6801** to the gateway.
- Frame format:
  ```
  [length : 4 bytes, big-endian] [control : 2 bytes] [source : 1] [target : 1] [UDS payload ...]
  ```
- **`length`** counts `source + target + UDS` (the control word is NOT counted).
- **control word:** `0x0001` — diagnostic data (request and response), `0x0002` — gateway ACK (echoes the header), `0x0011` — identification only (Section 2.1).
- **Addressing (typical):** tester = `0xF4`, NBT = `0x63`.
  - Request: `src=F4, tgt=63`.
  - ACK (0x0002): echoes `F4 63`.
  - Response (0x0001): swaps them -> `src=63, tgt=F4`.

Example (request `22 F1 01`): `00 00 00 05 00 01 F4 63 22 F1 01` (length=5 = F4,63,22,F1,01).

---

## 3. Identification (NBT vs NBT EVO)

- Request `22 F1 01` (ReadDataByIdentifier, DID `F101`) -> reply `62 F1 01 ...` with a list of SVK records (HWEL, CAFD, BTLD, SWFL, ...).
- Generation is determined by BTLD:
  - `00 00 12 75` -> **NBT** (hereafter "kind = NBT")
  - `00 00 1F FD` -> **NBT EVO** (hereafter "kind = EVO")
- If neither is present, the unit is not identified; do not proceed.

### Head-unit IP
- Request `22 17 2A` (DID `172A`) -> the reply `62 17 2A ...` contains the head unit's IPv4 on the internal network.
- Typical static ENET address at which the NBT answers directly: `169.254.199.99` (when discovery is not needed).

---

## 4. Full OPEN SSH sequence (UDS)

| Step | Purpose | UDS (hex) | Expected response |
|------|---------|-----------|-------------------|
| 1 | Read identification | `22 F1 01` | `62 F1 01 ...` |
| 2 | Read HU IP | `22 17 2A` | `62 17 2A ...` |
| 3 | Extended session | `10 03` | `50 03 ...` (may first get `7F 10 78` responsePending, then `50 03`) |
| 4 | Request challenge | `31 01 FD 2E FF FF FF FF` | `71 01 FD 2E` + **8 seed bytes** |
| 5 | Send response | `31 01 FD 2F 00 00 00 <wc>` + **key** | `71 01 FD 2F ...` |
| 6 | Open SSH | `31 01 FD AC` | `71 01 FD AC` (positive; **but SSH must still be verified for real**) |

- Step 4: from the reply `71 01 FD 2E ...` take the **last 8 bytes** — that is the seed.
- Step 6: a positive reply to `FD AC` is not a guarantee. Always verify the real TCP port 22 / SSH handshake before reporting success.

---

## 5. Response-submission frame format (step 5)

```
31 01 FD 2F  00 00 00 <wc>  <key...>
|__routine_|  |__reserved+wc_|  |_key_|
 FD2F  start
```
- `<wc>` = key length in 32-bit words:
  - **NBT:** key 128 bytes -> `wc = 0x20` (32 words) -> header `... FD 2F 00 00 00 20`
  - **NBT EVO:** key 256 bytes -> `wc = 0x40` (64 words) -> header `... FD 2F 00 00 00 40`

---

## 6. Key computation algorithm (seed -> key)

The scheme is identical for NBT and EVO; only the generation prefix, the key pair, and the result length differ.

**Input:** `seed` (8 bytes, from step 4), `generation` (NBT or EVO).

1. **Build a 16-byte block:**
   ```
   buf = FF FF FF FF  ||  <prefix(4)>  ||  seed(8)
   ```
   where `prefix` = `00 00 12 75` (NBT) or `00 00 1F FD` (EVO).
2. **Hash:** `h = MD5(buf)` -> 16 bytes. Then **reverse the byte order** of `h` and treat it as a large positive integer `m`
   (equivalently: `m = int.from_bytes(MD5(buf), 'little')`).
3. **Modular exponentiation (RSA-like):** `R = m^EXP mod MOD`
   (EXP is the private exponent, MOD is the modulus; pairs in Section 7).
4. **Encode the result:** `R` as big-endian into a fixed length (128 bytes NBT / 256 bytes EVO),
   then **reverse the order of the 32-bit words** (the bytes within each 4-byte word stay in place).
   The resulting array is the `key` that goes into the step-5 frame.

### Reference implementation (Python, for understanding the algorithm only)

```python
import hashlib

def nbt_calc_key(seed: bytes, generation: str) -> bytes:
    assert len(seed) == 8
    if generation == "NBT":
        prefix = bytes.fromhex("00001275"); EXP = NBT_EXP; MOD = NBT_MOD; nbytes = 128
    elif generation == "EVO":
        prefix = bytes.fromhex("00001FFD"); EXP = EVO_EXP; MOD = EVO_MOD; nbytes = 256
    else:
        raise ValueError("unknown generation")

    buf = bytes.fromhex("FFFFFFFF") + prefix + seed          # 16 bytes
    h   = hashlib.md5(buf).digest()                          # 16 bytes
    m   = int.from_bytes(h, "little")                        # reverse MD5 bytes -> integer
    R   = pow(m, EXP, MOD)                                   # m^EXP mod MOD
    be  = R.to_bytes(nbytes, "big")                          # big-endian
    key = b"".join(be[i:i+4] for i in range(nbytes-4, -1, -4))  # reverse order of 32-bit words
    return key

# step-5 frame:
#   wc = len(key)//4                      # 0x20 (NBT) / 0x40 (EVO)
#   payload = bytes([0x31,0x01,0xFD,0x2F, 0x00,0x00,0x00, wc]) + key
```

---

## 7. Constants (embedded key pairs)

> Hex strings in big-endian, used as integers for `pow(m, EXP, MOD)`.

### NBT (BTLD `00001275`) — 1024-bit / 128 bytes — **verified**
**EXP (NBT_EXP):**
```
998856008382ba602b6ca489a9d0778763472ed4924588b9cf551e80642c318e
25833855b6f428d52056176617cbcfd522767d8acdf3e25c0e1ec51eabcffb31
029dfae39af27f6f0dc26ada6cc870aa553c08c09d4e5cfc8d41cab301cca28a
b1a31264e25160071bf038a921ee53599a5bf763dcad2f779809e8db6d2ed8eb
```
**MOD (NBT_MOD):**
```
e64c8100c54417904122f6ce7eb8b34b14eac63edb684d16b6ffadc096424a55
3844d480926e3d3fb081231923b1b7bfb3b1bc5034edd38a152e27ae01b7f8cb
698f4b1452c247f6722ebcfa2a893294ae4ff2beb2258e9f97ba70b23f472447
fec8233c76494f75dff577a3112f02d5a64bf7a08e9d1e1e4087f880cd835173
```

### NBT EVO (BTLD `00001FFD`) — 2048-bit / 256 bytes — **NOT verified on hardware**
**EXP (EVO_EXP):**
```
8a11c1d8697b005b42b0a456584dd0e424435a8ca85d65c88f51c7e23d4f8077
602ca500696656c1e183b7ac58725b23d0d0b44d8a3e12d3c711493e010e0acf
360753a96163be0557cba0e40ddffb1d7142bfd6ca01fdd25b49b8b0a0259db8
c3e18327f5122d75bdd2e0d2fa0386cbfa016af68a166a962abed18683724b0c
1e0bed700450644cf151170444f9f991a10e0e6264cd368f0647793e52ebe4d8
870bd2729d87a3e420f65eab35761b44b304dac51c8f545ae9d7dfc602b4adbc
08433673773be694bdf6a55dd711e5117ae01b84fa9c0c1db89f451e7cb7efdd
5abd4d4a2987548a2fc4fc5d08fbe6d6cfa1a5a845170151d2614626f344f42b
```
**MOD (EVO_MOD):**
```
cf1aa2c49e388088e408f6818474b956366507d2fc8c18acd6faabd35bf740b3
1042f7809e198222d245938284ab88b5b9390e744f5d1c3daa99eddd01951036
d10afd7e12159d0803b1715614cff8ac29e41fc22f02fcbb88ee9508f0386c95
25d244bbef9b44309cbc513c77054a31f7022071cf219fe1401e3a49c52b7093
f996187eb85008595850aec5b4e4af13aeb37003198e446fa33d6a4725fa590d
1abcd28b7b87d309d316ac7c59c7d38f526f7db32c8a05642fc2bfd11773642529
17133fa40ee0a1ceaf4b5f4c65f1daca49e8fe5b608de769ec09242a85eb1eaa
4230d4a566173d8c1ab97993bbdaf4e9d2dd83cdf7c80d35a0fbd0cd1e1411
```

---

## 8. Verified example (NBT, real capture)

Data from a real exchange (tester `169.254.65.171` -> gateway `169.254.7.118`, VIN `WBAXXXXXXXXXXXXXX`, unit is NBT):

```
seed (from 71 01 FD 2E):  7e06b80cdb55937b
buf  (FFFFFFFF|1275|seed): ffffffff000012757e06b80cdb55937b
MD5(buf):                 f3633e4320ca1420bc779c99f7b64b55
```
The computed (and actually sent in `31 01 FD 2F 00 00 00 20`) key, 128 bytes:
```
79ef7b6a926fbcd427e1a0014bfc37214ed46e686d305543305bf64ca7a33d2f
54021886566e29b7c3b2380d65e48b00c6f74437ff83fd3efef2dbe4e069055f
de070013a145c4f4fab309872626cb45279deee942b770292d4d83459c398901
535f2eccd5d45ae9524bf3b3b3ef862830e4bdca58bcf9d47986edbaa5eca82c
```
The algorithm of Section 6 with the NBT pair of Section 7 reproduces this key **exactly** — use it as a self-check for any implementation.

### 8.1 Real raw HSFZ frames (byte-for-byte from the capture)

Full frame format: `[length:4][control:2][src:1][tgt:1][UDS]`. Directions: `F4`=tester, `63`=NBT.

**Discovery (UDP 6811):**
```
request  (tester->broadcast):  000000000011
                              |_len=0_||ctrl 0x0011|
response (gateway->tester):    00000032 0011 444941474144523130424d574d4143303031413337585858585858424d5756494e5742415858585858585858585858585858
  ASCII: "DIAGADR10" "BMWMAC001A37XXXXXX" "BMWVINWBAXXXXXXXXXXXXXX"
```

**Security exchange (TCP 6801):**
```
challenge (tester->gw):  0000000a 0001 f4 63 3101fd2e ffffffff
seed      (gw->tester):  0000000e 0001 63 f4 7101fd2e 7e06b80cdb55937b
                                                       |____ seed (8 bytes) ____|
submit    (tester->gw):  0000008a 0001 f4 63 3101fd2f 00000020
                         79ef7b6a926fbcd427e1a0014bfc37214ed46e686d305543305bf64ca7a33d2f
                         54021886566e29b7c3b2380d65e48b00c6f74437ff83fd3efef2dbe4e069055f
                         de070013a145c4f4fab309872626cb45279deee942b770292d4d83459c398901
                         535f2eccd5d45ae9524bf3b3b3ef862830e4bdca58bcf9d47986edbaa5eca82c
ack       (gw->tester):  00000007 0002 f4 63 3101fd2f 00
result    (gw->tester):  00000006 0001 63 f4 7101fd2f
open      (tester->gw):  00000006 0001 f4 63 3101fdac
open ok   (gw->tester):  00000006 0001 63 f4 7101fdac
```
(In `submit`, the 128 key bytes are shown across 4 lines as a continuous stream — it is one uninterrupted block right after `00000020`.)

---

## 9. Closing SSH

- A separate routine: `31 03 A0 B0` (RoutineControl, requestRoutineResults, routine `A0B0`).
- Response `71 03 A0 B0 ...` -> command accepted.

---

## 10. SSH login and post-open

- Host: head-unit IP (from step 2 or `169.254.199.99`), **port 22**, user **`root`**.
- On the unit the service is brought up via `inetd` (`/etc/inetd.conf` stock-includes the lines `ssh ... /bin/sshd sshd -i` and `telnet ... /bin/telnetd`).
- The old NBT negotiates only legacy HMACs — the SSH client must support at least one of: `hmac-sha2-256`, `hmac-sha2-512`, `hmac-sha1`, `hmac-md5`.
- **Mandatory:** after `FD AC`, verify the real TCP port 22 / SSH handshake. A positive UDS reply is not an open SSH.

---

## 11. Notes on implementation reliability and safety

- A single failed diagnostic step -> **never report success**; consider the connection unusable after a failure, with no silent retries.
- For each UDS request use absolute bounded response deadlines; account for `responsePending` (`7F xx 78`).
- Before unlocking, confirm the unit's identification/software did not change between steps (otherwise stop).
- Validate the EVO branch against a real EVO capture before trusting it (seed is 8 bytes; expected key length 256 bytes; `wc = 0x40`).

---

*Technical reference derived from own static analysis and cross-checked against a real ENET capture. The NBT branch is confirmed; the EVO branch is structurally reconstructed and needs hardware validation.*
