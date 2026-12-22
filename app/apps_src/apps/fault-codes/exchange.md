# Fault memory: exchange between page and reader

The page (`libFaultCodes.so`, inside the iDrive process) never talks to a control unit. For every operation it starts
the short-lived reader `nbt_faults` and shows what the reader publishes. Paths are in [ram_files.h](ram_files.h).

## Starting the reader

```
nbt_faults <app folder> search <op>
nbt_faults <app folder> read <op>
nbt_faults <app folder> clear <unit> <until> <op>
```

- `<app folder>`: the installed app folder; the reader loads `dtc-texts.txt` from it and looks codes up in `faults.db`
  ([format](texts/README.md)).
- `<op>`: a decimal number the page chooses, different for every operation of one page process.
- `<unit>`: two hex digits `00`..`EF`. `63` (the head unit) answers on its local diagnostic port, every other unit
  over the MOST tunnel. Anything else is refused with `end failed unit`.
- `<until>`: the monotonic time in ms (CLOCK_MONOTONIC, as the page reads it) after which the clear must not be
  sent: 2 s after the driver pressed Clear now, earlier when a stationary engine or vehicle speed reading goes stale.
- `search` asks every address of the `A` lines of `dtc-texts.txt` (a short identification timeout), lists only the
  units that answered and keeps their addresses in `<app folder>/units`, one per line.
- `read` asks the units of `<app folder>/units`, and lists every one of them, a silent one as `no-reply`. Without that
  file it searches. The head unit comes first, before the MOST lock is taken. `clear` sends at most one clear request and then reads that unit again when the
  transport is available. The reader sends the clear only before `<until>` and within 2 s of its own start, and
  skips it if the Boost lock is held. The page stops a clear reader at once when the engine runs, the car moves,
  a reading is lost or the page closes.
- The page offers a clear only after a complete read of an identified unit in the last 5 minutes.

The page starts at most one reader at a time and gives up waiting after 300 s; the reader stops itself at 280 s.

## Progress

`fault-codes.progress` holds one line, replaced as a whole (write a temporary file, then rename):

```
op <op> <unit or -> <step>
```

`<step>` is one of `waiting-lock`, `identifying`, `reading`, `clearing`, `rereading`.

## Result

`fault-codes.result` is written once per operation, as a whole (temporary file, then rename). ASCII text, LF line
ends, one record per line, single spaces between fields:

```
fault-codes 3
op <op> <read|search|clear> <unit or all>
unit <unit> <state> <count> <index> <variant> <name>
fault <unit> <code> <status> <match> <text>
more <unit> <n>
clear <unit> <outcome>
end <done|busy|failed <reason>>
```

- `unit`: one line per unit asked, before that unit's `fault` lines.
  - `<state>`: `ok`, `no-reply`, `refused-XX` (the unit's negative response code in hex), `incomplete` (the reply was
    cut, malformed, or offered neither pending nor confirmed status) or `busy` (the MOST tunnel lock was not free in
    time).
  - `<count>`: the number of `fault` lines that follow for this unit.
  - `<index>`: the unit's diagnostic index from `22 F1 50` as hex, or `-`.
  - `<variant>`: the name of that index in `faults.db`, at most 23 bytes with `_` for a space, or `-`.
  - `<name>`: the rest of the line, at most 47 bytes: the unit's name from its `A` line, or `Unit XX`.
  - At most 40 units; the page keeps them in the order they come.
- `fault`: `<code>` six hex digits, `<status>` the ISO 14229 status byte as two hex digits, `<text>` the rest of the
  line, at most 160 bytes. `<match>`: `exact` when the text belongs to this variant of the unit, `near` when it may
  belong to another one, `none` when no description is known and the text is empty.
- `more`: written when a unit reported more than 40 faults; `<n>` faults were not listed.
- `clear`: only for `clear`, before the unit's lines of the reading that follows. `<outcome>` is `cleared`,
  `refused-XX`, `unknown` or `blocked-<reason>`. `unknown` means the request may have reached the unit and no
  definitive reply arrived. `blocked-late` means the send window expired before the request was sent.
  `blocked-busy` means the Boost lock was held when the reader tried to acquire it.
- `end`: always the last line. A file without it is incomplete and must not be shown as a result.

A unit with state `ok` and count `0` is the only way to say "no faults". Every failure is reported as such and never
as an empty fault list.
