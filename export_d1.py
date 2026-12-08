"""Export db.sqlite3 into D1-importable SQL files."""

import sqlite3
from pathlib import Path

DB = Path("db.sqlite3")
OUT_SCHEMA = Path("d1_schema.sql")
OUT_DATA = Path("d1_data.sql")

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
cur = con.cursor()

tables = [
    r[0]
    for r in cur.execute(
        "select name from sqlite_master "
        "where type='table' and name not like 'sqlite_%' order by name"
    )
]


def q(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, bytes):
        return "X'" + value.hex() + "'"
    return "'" + str(value).replace("'", "''") + "'"


schema = []
for name in tables:
    row = cur.execute(
        "select sql from sqlite_master where type='table' and name=?", (name,)
    ).fetchone()
    if row and row[0]:
        schema.append(row[0] + ";")
    for idx in cur.execute(
        "select sql from sqlite_master "
        "where type='index' and tbl_name=? and sql is not null",
        (name,),
    ):
        schema.append(idx[0] + ";")

OUT_SCHEMA.write_text("\n".join(schema), encoding="utf-8")

data = []
for name in tables:
    cols = [r[1] for r in cur.execute(f'pragma table_info("{name}")')]
    collist = ", ".join(f'"{c}"' for c in cols)
    for row in cur.execute(f'select * from "{name}"'):
        vals = ", ".join(q(row[c]) for c in cols)
        data.append(f'INSERT INTO "{name}" ({collist}) VALUES ({vals});')

OUT_DATA.write_text("\n".join(data), encoding="utf-8")

print(f"{len(tables)} tables -> {OUT_SCHEMA}")
print(f"{len(data)} rows -> {OUT_DATA}")
