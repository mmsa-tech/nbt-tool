<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- what a DID profile holds and how the profiles are generated -->

# DID profiles

The same reading has another DID, length or scale in another control unit. Boost pressure is DID 4205 at
0.078125 hPa per unit in the N55's MEVD17.2, 4205 at about 0.0829 hPa in the Siemens MSD87 and 4841 at
0.091554 hPa in the N47 and N57 diesels. A profile names these per diagnostic table, so an app asks for
`boost_abs` and the Manager finds the DID for the car it is connected to.

- `values.json` lists the logical values, the control unit each one comes from and how to find it in a table:
  by its result name or by a pattern on its description.
- `tables.json` lists the diagnostic tables the profiles are made from.
- `profiles.json` is generated: per table, each value with its DID, reply length, sign, MUL, DIV, ADD and unit.
  A value is left out when the table has no matching row, when its unit differs or when its type is not an
  integer the reader can decode.

Regenerate after changing `values.json` or `tables.json`, from a folder with the tables' descriptions as
`<table>.md` files (the format of the EdiabasX SGBD reference):

```sh
python tools/profiles/make_profiles.py <folder>
```

The descriptions come from BMW's tables, so a profile says what the table defines, not what a given car
answers. The MEVD17.2 profile gives the same boost DIDs and scales as the Boost and torque defaults.
