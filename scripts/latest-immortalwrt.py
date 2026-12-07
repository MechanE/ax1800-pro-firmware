# SPDX-License-Identifier: GPL-2.0-only
import json
import re
import sys


overview = json.load(sys.stdin)
versions = [
    version for version in overview["latest"]
    if isinstance(version, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
]
if not versions:
    sys.exit("ImmortalWrt did not advertise a stable version")
print(max(versions, key=lambda version: tuple(map(int, version.split(".")))))
