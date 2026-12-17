#!/usr/bin/env python3
"""Export source-recipe metadata from the installed APK database."""
import csv
import re
import sys
from pathlib import Path

def inventory(db):
    for record in db.split("\n\n"):
        fields = {}
        for line in record.splitlines():
            if len(line) >= 2 and line[1] == ":" and line[0] in "PVoLUc":
                fields[line[0]] = line[2:]
        if "P" not in fields or "V" not in fields:
            continue
        rev = fields.get("c", "")
        recipe = (
            "https://gitlab.alpinelinux.org/alpine/aports/-/tree/" + rev
            if re.fullmatch(r"[0-9a-f]{40}", rev)
            else "https://gitlab.alpinelinux.org/alpine/aports"
        )
        yield [fields["P"], fields["V"], fields.get("o", ""), fields.get("L", ""),
               fields.get("U", ""), rev, recipe]

if __name__ == "__main__":
    db, target = (Path(p) for p in sys.argv[1:])
    with target.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, delimiter="\t")
        writer.writerow(["package", "version", "origin", "license", "upstream", "aports_commit", "source_recipe_tree"])
        writer.writerows(sorted(inventory(db.read_text(encoding="utf-8")), key=lambda row:row[0]))
