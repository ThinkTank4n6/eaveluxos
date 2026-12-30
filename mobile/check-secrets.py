# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""For the two check scripts: saves a secret readable, as the first test
version did ("plant"), or says whether every saved secret is encrypted
("check"). The secret is a made-up one."""
import sqlite3
import sys

con = sqlite3.connect(sys.argv[2])
if sys.argv[1] == "plant":
    con.execute("INSERT OR REPLACE INTO secrets VALUES('webhook_token', '\"readable-1234\"')")
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
else:
    rows = dict(con.execute("SELECT key, value FROM secrets"))
    if "webhook_token" not in rows or not all(v.startswith("enc1:") for v in rows.values()):
        sys.exit("A saved secret isn't encrypted.")
con.close()
