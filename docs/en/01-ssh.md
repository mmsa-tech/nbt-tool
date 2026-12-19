[← README](../../README.en.md) · **SSH access / NBT** · [Apple Music FIX →](02-apple-music-fix.md)

# 🔑 SSH access / NBT

<img src="../img/en_tab0.png" width="820">

The main tab. Here the app finds the car over ENET, opens SSH on the NBT and keeps the connection settings.
Every other tab uses them, so those tabs have no IP or password fields of their own.

## Buttons

| Button | What happens | Changes the NBT? |
|---|---|---|
| **FIND CAR** | UDP broadcast `0x0011` to port 6811 from **every** PC network adapter separately. The ZGW answers `DIAGADR…BMWMAC…BMWVIN…`. The app then reads the NBT (`22 F1 01`) and the SSH state | no |
| **READ NBT IP** | `22 17 2A`: the head unit's internal IP, filled into the SSH field | no |
| **CHECK SSH** | TCP 22 + SSH banner. No diagnostics are opened | no |
| **OPEN SSH** | The full UDS sequence below, then a check that port 22 really opened | enables the SSH service |
| **COPY SSH DETAILS** | IP / port / login to the clipboard, for PuTTY or WinSCP | no |
| **REBOOT NBT** | UDS `11 01` (ECU hard reset) over ENET | reboot |

## How SSH is opened

```
discovery (UDP 6811) → TCP 6801 to the ZGW (HSFZ)
  22 F1 01                 identify: BTLD 00001275 = NBT, 00001FFD = NBT EVO
  22 17 2A                 head-unit IP
  10 03                    extended session (7F 10 78 possible → wait)
  31 01 FD 2E FF FF FF FF  challenge → 8-byte seed
  key = MD5 + RSA(seed)    the manufacturer key built into the official tool
  31 01 FD 2F 00 00 00 wc  + key
  31 01 FD AC              open SSH
  → verify TCP 22 / the SSH banner (a positive UDS answer does not yet mean SSH is open)
close: 31 03 A0 B0
```

HSFZ frame: `[length 4 B BE][control 2 B][src][tgt][UDS…]`, tester `F4`, NBT `63`. Control `0001` is data,
`0002` is the gateway ACK.

The full analysis (seed → key, constants, a real capture): **[reference/ssh_unlock_spec.md](reference/ssh_unlock_spec.md)**.

## Code

| File | Contents |
|---|---|
| `app/nbt_ssh_open.py` | engine: identify, open, close, `--state-file` (the pre-open state, bound to VIN, SVK and the NBT address) |
| `app/nbt_net.py` | ZGW discovery on all adapters (Wi-Fi + ENET at once is fine) |
| `app/enet_diag.py` | HSFZ client and `discover_zgw()` for the «Reboot NBT» button |

## Notes

- **Several network cards.** A `255.255.255.255` broadcast from one socket goes out only through the adapter of the
  default route, so the gateway is "not found". NBT Tool broadcasts from each adapter separately.
- **Old SSH.** The NBT only negotiates old HMACs (`hmac-sha1`, `hmac-md5`, `hmac-sha2-256`). The built-in paramiko supports them.
- The default login is `root@169.254.199.99:22`. The password is the NBT factory password, built into `mediabt_fix.py`.
