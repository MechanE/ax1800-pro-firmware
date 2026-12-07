# SPDX-License-Identifier: GPL-2.0-only
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tarfile


build_dir, release_dir = map(Path, sys.argv[1:3])
version, revision, commit = sys.argv[3:6]
image, = build_dir.glob("*jdcloud_re-ss-01-squashfs-sysupgrade.bin")
root = "sysupgrade-jdcloud_re-ss-01"
with tarfile.open(image, mode="r:") as archive:
    control = archive.extractfile(f"{root}/CONTROL").read().splitlines()
    if b"BOARD=jdcloud_re-ss-01" not in control:
        sys.exit("Unexpected sysupgrade board")
    for name, maximum, magic in (
        ("kernel", 12 * 1024**2, bytes.fromhex("d00dfeed")),
        ("root", 2048 * 1024**2, b"hsqs"),
    ):
        member = archive.getmember(f"{root}/{name}")
        if not member.isfile() or not 4 <= member.size <= maximum:
            sys.exit(f"Invalid {name} payload size: {member.size}")
        if archive.extractfile(member).read(4) != magic:
            sys.exit(f"Unexpected {name} image format")

manifests = sorted(build_dir.glob("*.manifest"))
if len(manifests) != 1:
    sys.exit(f"Expected one device manifest, found {len(manifests)}")
manifest = manifests[0]
installed = {line.split()[0] for line in manifest.read_text().splitlines() if line.strip()}
required = {
    "honk", "luci-app-honk", "lucky", "luci-app-maofan", "luci-theme-maofan",
    "kmod-qca-nss-drv", "kmod-qca-nss-ecm", "kmod-ath11k", "kmod-ath11k-ahb",
    "ath11k-firmware-ipq6018", "ipq-wifi-jdcloud_re-ss-01", "wpad-openssl",
}
if missing := required - installed:
    sys.exit(f"Missing packages: {', '.join(sorted(missing))}")

release_dir.mkdir(parents=True, exist_ok=True)
tag = f"ax1800-v{version}-r{revision}"
asset = f"{tag}-jdcloud_re-ss-01-squashfs-sysupgrade.bin"
digest = hashlib.sha256(image.read_bytes()).hexdigest()
shutil.copyfile(image, release_dir / asset)
shutil.copyfile(manifest, release_dir / "packages.manifest")
(release_dir / "SHA256SUMS").write_text(f"{digest}  {asset}\n")
(release_dir / "ax1800-build.json").write_text(json.dumps({
    "board": "jdcloud,re-ss-01",
    "target": "qualcommax/ipq60xx",
    "upstream_version": version,
    "upstream_commit": commit,
    "revision": int(revision),
    "release_tag": tag,
    "image": asset,
    "sha256": digest,
}, indent=2) + "\n")
