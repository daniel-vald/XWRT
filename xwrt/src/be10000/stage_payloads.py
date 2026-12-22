"""Stage application payloads for the BE10000 OpenWrt buildroot."""

import gzip
from pathlib import Path
import re
import tarfile

import home_luci

HERE = Path(__file__).resolve().parent


def write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(mode)


def copy(path, target, mode=0o644):
    write(target, path.read_bytes(), mode)


def package_payload(path, destination, discard):
    with tarfile.open(path, "r:*") as package:
        with tarfile.open(fileobj=package.extractfile("./data.tar.gz"), mode="r:gz") as payload:
            for entry in payload:
                name = entry.name.removeprefix("./")
                if entry.isdir() or discard(name):
                    continue
                relative = Path(name)
                if not entry.isfile() or relative.is_absolute() or ".." in relative.parts:
                    raise ValueError(f"Unexpected member in {path.name}: {entry.name}")
                write(destination / relative, payload.extractfile(entry).read(), entry.mode & 0o777)


def omit_from_openclash(name):
    filename = Path(name).name
    return (filename.endswith((".mmdb", ".dat", ".mrs", ".ipset", ".db"))
            or re.search(r"\.zh[-_][^.]+\.lmo$", filename) is not None)


def stage_openclash(inputs, output):
    app = output / "luci-app-openclash"
    package_payload(inputs / "openclash.ipk", app, omit_from_openclash)
    config = (app / "etc/config/openclash").read_text()
    defaults_section = config.lstrip().split("\nconfig ", 1)[0]
    if not re.search(r"^\s*option enable '0'$", defaults_section, re.M):
        raise ValueError("Unexpected OpenClash startup policy")

    # The upstream defaults otherwise create empty routing sets from the absent country lists.
    defaults = app / "etc/uci-defaults/luci-openclash"
    script = defaults.read_text()
    start, stop = "#Set Chnroute Format\n", "#Set Dashboard Secret\n"
    if script.count(start) != 1 or script.count(stop) != 1:
        raise ValueError("Unexpected OpenClash defaults")
    before, _, remaining = script.partition(start)
    _, marker, after = remaining.partition(stop)
    write(defaults, (before + marker + after).encode(), 0o755)
    name = "usr/lib/lua/luci/i18n/openclash.ru.lmo"
    copy(home_luci.FILES / "root" / name, app / name)

    mihomo = output / "mihomo"
    core = mihomo / "etc/openclash/core/clash_meta"
    with gzip.open(inputs / "mihomo.gz", "rb") as stream:
        write(core, stream.read(), 0o755)
    (mihomo / "usr/bin").mkdir(parents=True)
    (mihomo / "usr/bin/mihomo").symlink_to("/etc/openclash/core/clash_meta")


def stage_adguardhome(source, agh):
    with tarfile.open(source, "r:gz") as archive:
        for name in ("AdGuardHome", "LICENSE.txt"):
            write(agh / "opt/AdGuardHome" / name, archive.extractfile(f"./AdGuardHome/{name}").read(),
                  0o755 if name == "AdGuardHome" else 0o644)
    write(agh / "lib/upgrade/keep.d/xwrt-adguardhome",
          b"/etc/adguardhome/\n/opt/AdGuardHome/work/\n")
    copy(HERE / "applications/adguardhome.init", agh / "etc/init.d/adguardhome", 0o755)
    copy(HERE / "applications/adguardhome.lua", agh / "usr/lib/lua/luci/controller/xwrt_adguardhome.lua")


def stage_services(inputs, output):
    stage_adguardhome(inputs / "AdGuardHome_linux_arm64.tar.gz", output / "adguardhome")

    ttyd = output / "ttyd"
    package_payload(inputs / "ttyd-dv2.ipk", ttyd, lambda name: False)
    config = ttyd / "etc/config/ttyd"
    contents = config.read_bytes()
    if contents.count(b"option enable '1'") != 1:
        raise ValueError("Unexpected protected ttyd configuration")
    write(config, contents.replace(b"option enable '1'", b"option enable '0'"))
    copy(HERE / "ttyd.locations", ttyd / "etc/nginx/conf.d/xwrt-ttyd.locations")
    copy(HERE / "ttyd-nginx.conf", ttyd / "etc/nginx/conf.d/xwrt-ttyd.conf")
