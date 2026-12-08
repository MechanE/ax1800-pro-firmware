# SPDX-License-Identifier: GPL-2.0-only
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory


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
    "kmod-zram", "zram-swap",
    "vlmcsd", "luci-app-vlmcsd", "luci-i18n-vlmcsd-zh-cn",
    "miniupnpd-nftables", "luci-app-upnp", "luci-i18n-upnp-zh-cn",
}
if missing := required - installed:
    sys.exit(f"Missing packages: {', '.join(sorted(missing))}")

with TemporaryDirectory(prefix="ax1800-verify-") as scratch, tarfile.open(image, mode="r:") as archive:
    rootfs = Path(scratch) / "rootfs.squashfs"
    with rootfs.open("wb") as file, archive.extractfile(f"{root}/root") as member:
        shutil.copyfileobj(member, file)
    apk_database = subprocess.check_output(
        ["unsquashfs", "-cat", str(rootfs), "lib/apk/db/installed"], text=True
    )
    baked_in = {line[2:] for line in apk_database.splitlines() if line.startswith("P:")}
    if missing := required - baked_in:
        sys.exit(f"Packages absent from SquashFS: {', '.join(sorted(missing))}")
    for filename in (
        "usr/libexec/ax1800-firmware-check",
        "www/luci-static/resources/view/system/ax1800-firmware.js",
        "lib/wifi/mac80211.uc",
        "etc/init.d/zram",
        "usr/bin/vlmcsd",
        "usr/sbin/miniupnpd",
        "usr/share/luci/menu.d/luci-app-vlmcsd.json",
        "usr/share/luci/menu.d/luci-app-upnp.json",
        "lib/upgrade/re-ss-01.sh",
    ):
        content = subprocess.check_output(["unsquashfs", "-cat", str(rootfs), filename])
        if not content or (filename.endswith(".uc") and b"let disable_radio" not in content):
            sys.exit(f"Expected firmware adaptation absent: {filename}")

    upgrade_view = "www/luci-static/resources/view/system/ax1800-firmware.js"
    packaged_view = subprocess.check_output(["unsquashfs", "-cat", str(rootfs), upgrade_view])
    source_view = Path(__file__).resolve().parents[1] / "files" / upgrade_view
    if packaged_view != source_view.read_bytes():
        sys.exit("The LuCI firmware update view does not match this project's source")

    platform = subprocess.check_output(
        ["unsquashfs", "-cat", str(rootfs), "lib/upgrade/platform.sh"]
    )
    if b're_ss_01_check_image "$1"' not in platform or b're_ss_01_do_upgrade "$1" || exit 1' not in platform:
        sys.exit("RE-SS-01 upgrade checks are not wired into sysupgrade")

    for service, expected in (
        ("vlmcsd", {"enabled": "0", "auto_activate": "0", "internet_access": "0"}),
        ("upnpd", {"enabled": "0", "secure_mode": "1", "internal_iface": "lan"}),
    ):
        config = subprocess.check_output(
            ["unsquashfs", "-cat", str(rootfs), f"etc/config/{service}"], text=True
        )
        options = {}
        for line in config.splitlines():
            fields = shlex.split(line, comments=True)
            if len(fields) == 3 and fields[0] == "option":
                options[fields[1]] = fields[2]
        if any(options.get(key) != value for key, value in expected.items()):
            sys.exit(f"Unexpected {service} defaults in the firmware")

    metadata = subprocess.check_output(
        ["unsquashfs", "-cat", str(rootfs), "etc/ax1800-build"], text=True
    ).splitlines()
    if f"UPSTREAM_VERSION={version}" not in metadata or f"PROJECT_REVISION={revision}" not in metadata:
        sys.exit("The firmware release metadata does not match the requested version and revision")

    defaults = subprocess.check_output(
        ["unsquashfs", "-cat", str(rootfs), "etc/uci-defaults/60-ax1800-zram"], text=True
    )
    if "zram_size_mb=128" not in defaults:
        sys.exit("The default ZRAM capacity is absent from the firmware")

    boot_link = subprocess.check_output(
        ["unsquashfs", "-ll", str(rootfs), "etc/rc.d/S15zram"], text=True
    )
    if "etc/rc.d/S15zram -> ../init.d/zram" not in boot_link:
        sys.exit("ZRAM swap is not enabled at boot")

    lucky_info = subprocess.check_output(
        ["unsquashfs", "-cat", str(rootfs), "usr/share/lucky/core-info"], text=True
    ).splitlines()
    lucky_core = subprocess.check_output(["unsquashfs", "-cat", str(rootfs), "usr/bin/lucky"])
    if len(lucky_info) != 3 or not all(lucky_info) or lucky_info[2] != hashlib.sha256(lucky_core).hexdigest():
        sys.exit("Packaged Lucky metadata does not match the installed executable")

    lucky_boot = subprocess.check_output(
        ["unsquashfs", "-ll", str(rootfs), "etc/rc.d/S98ax1800-lucky-cache"], text=True
    )
    if "etc/rc.d/S98ax1800-lucky-cache -> ../init.d/ax1800-lucky-cache" not in lucky_boot:
        sys.exit("The guarded Lucky cache warmup is not enabled at boot")

    modules = subprocess.check_output(["unsquashfs", "-ls", str(rootfs), "lib/modules"], text=True)
    for module in ("zram.ko", "zsmalloc.ko"):
        if not any(path.endswith((f"/{module}", f"/{module}.gz", f"/{module}.xz", f"/{module}.zst"))
                   for path in modules.splitlines()):
            sys.exit(f"The firmware is missing {module}")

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
