#!/usr/bin/env python3
"""Install the GitHub updater in the XWRT NAND image."""

import json
from pathlib import Path
import re
import shutil


HERE = Path(__file__).resolve().parent
FLASH = "www/luci-static/resources/view/system/flash.js"
VIEW = "www/luci-static/resources/xwrt/ota.js"
ACL = "usr/share/rpcd/acl.d/luci-mod-system.json"
HELPER = "usr/libexec/xwrt-ota"
UPLOAD = "usr/libexec/xwrt-upload"
REVISION = "etc/xwrt-ota-revision"
BUILD = "etc/xwrt-ota-build"


def stage(root, revision, build=1):
    if not re.fullmatch(r"[1-9][0-9]{0,5}", str(revision)):
        raise ValueError("Invalid OTA revision")
    if not re.fullmatch(r"[1-9][0-9]{0,5}", str(build)):
        raise ValueError("Invalid OTA build")
    flash = root / FLASH
    content = flash.read_text()
    sysupgrade = "o.onclick=L.bind(this.handleSysupgrade,this,storage_size,has_rootfs_data);"
    ota_row = """
    o=ss.option(form.Button,'xwrt_ota',ota.networkTitle);
    o.inputstyle='action important';
    o.inputtitle=ota.label;
    o.onclick=()=>ota.check();
"""
    upload_section = """
o=s.option(form.SectionValue,'xwrt_file_upload',form.NamedSection,'actions','actions',
    ota.uploadHeading,ota.uploadDescription);
ss=o.subsection;
o=ss.option(form.Button,'xwrt_upload',ota.uploadFieldTitle);
o.inputstyle='action important';
o.inputtitle=ota.uploadLabel;
o.onclick=()=>ota.upload();
"""
    for anchor, replacement in (
        ("'require ui';", "'require ui';'require xwrt.ota as ota';"),
        (sysupgrade + "}", sysupgrade + ota_row + "}" + upload_section),
    ):
        if content.count(anchor) != 1:
            raise ValueError(f"{flash}: expected one occurrence of {anchor!r}")
        content = content.replace(anchor, replacement, 1)
    flash.write_text(content)

    acl = root / ACL
    entries = json.loads(acl.read_text())
    access = entries["luci-mod-system-flash"]["write"]["file"]
    access[f"/{HELPER} check"] = ["exec"]
    for action in ("prepare", "status", "install"):
        access[f"/{HELPER} {action} [0-9a-f]*"] = ["exec"]
    shutil.copyfile(HERE / "xwrt-ota", root / HELPER)
    (root / HELPER).chmod(0o755)
    (root / REVISION).write_text(f"{revision}\n")
    (root / BUILD).write_text(f"{build}\n")
    (root / "etc/xwrt-ota-channel").write_text("public\n")
    access[f"/{UPLOAD} prepare"] = ["exec"]
    access[f"/{UPLOAD} discard /tmp/xwrt-uploads/upload.*"] = ["exec"]
    access[f"/{UPLOAD} finish /tmp/xwrt-uploads/upload.* *"] = ["exec"]
    access["/tmp/xwrt-uploads/upload.*/incoming"] = ["write"]
    acl.write_text(json.dumps(entries, indent="\t") + "\n")

    shutil.copyfile(HERE / "xwrt-upload", root / UPLOAD)
    (root / UPLOAD).chmod(0o755)
    shutil.copyfile(HERE / "ota.js", root / VIEW)
