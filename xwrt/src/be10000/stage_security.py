#!/usr/bin/env python3
"""Prepare the private security files for the home image or the running router."""

import argparse
import hashlib
from ipaddress import ip_address
from pathlib import Path
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stage_payloads import copy, write


SOURCE = Path(__file__).resolve().with_name("home-security")
VPN_ARCHIVE_SHA256 = "f39d7eec102ac1bfada80a2cb6453a507d7a7a381af09ef0fb62ea6fa88374aa"
VPN_RELEASE = "adguardvpn-cli-1.8.3-linux-aarch64"


def stage(destination, ignore_addresses, vpn_archive=None):
    if vpn_archive and hashlib.sha256(vpn_archive.read_bytes()).hexdigest() != VPN_ARCHIVE_SHA256:
        raise ValueError("Unexpected AdGuard VPN CLI archive SHA-256")
    destination.mkdir(parents=True, exist_ok=False)
    config = (SOURCE / "dropbear.local.in").read_text().format(
        ignore_addresses=" ".join(str(address) for address in dict.fromkeys(ignore_addresses)),
    )
    write(destination / "etc/fail2ban/jail.d/xwrt-dropbear.local", config.encode(), 0o600)
    copy(SOURCE / "xwrt-fail2ban-log", destination / "etc/init.d/xwrt-fail2ban-log", 0o755)
    copy(SOURCE / "keep.conf", destination / "lib/upgrade/keep.d/xwrt-security", 0o644)
    if vpn_archive is None:
        return

    with tarfile.open(vpn_archive) as archive:
        for name, mode in (("adguardvpn-cli", 0o755), ("adguardvpn-cli.sig", 0o644),
                           ("bash-completion.sh", 0o644)):
            with archive.extractfile(f"{VPN_RELEASE}/{name}") as stream:
                write(destination / "opt/adguardvpn_cli" / name, stream.read(), mode)
    commands = destination / "usr/bin"
    commands.mkdir(parents=True)
    (commands / "adguardvpn-cli").symlink_to("/opt/adguardvpn_cli/adguardvpn-cli")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--ignore-ip", type=ip_address, required=True, action="append")
    parser.add_argument("--adguard-vpn-archive", type=Path)
    args = parser.parse_args()
    stage(args.destination, args.ignore_ip, args.adguard_vpn_archive)
