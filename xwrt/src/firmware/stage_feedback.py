#!/usr/bin/env python3
"""Stage XWRT feedback in the selected LuCI feed and product package."""
import argparse
from pathlib import Path
import shutil


HERE = Path(__file__).resolve().parent


def replace_once(path, anchor, updated):
    original = path.read_text()
    if original.count(anchor) != 1:
        raise ValueError(f"Unexpected source in {path}")
    path.write_text(original.replace(anchor, updated))


def stage(tree):
    sources = HERE / "feedback"
    payload = tree / "package/xwrt-home/payload/xwrt-home"
    payload_files = {
        "feedback.js": "www/luci-static/resources/xwrt/feedback.js",
        "xwrt-feedback.uc": "usr/share/ucode/xwrt_feedback.uc",
        "xwrt-feedback.json": "usr/share/luci/menu.d/xwrt-feedback.json",
    }
    for source, target in payload_files.items():
        dest = payload / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sources / source, dest)

    feed = tree / "feeds/luci"
    footer = feed / "themes/luci-theme-bootstrap/ucode/template/themes/bootstrap/footer.ut"
    replace_once(footer, '\t\t</footer>\n\t\t<script>L.require(\'menu-bootstrap\')</script>', '''\t\t\t<span style="margin-left:auto;text-align:right;padding-left:1rem">
\t\t\t\t<a id="xwrt-feedback-link" hidden></a>
\t\t\t</span>
\t\t</footer>
\t\t<script>
\t\t\tL.require('menu-bootstrap');
\t\t\tL.require('xwrt.feedback').then(function (feedback) { feedback.mount(); });
\t\t</script>''')

    overview = feed / "modules/luci-mod-status/htdocs/luci-static/resources/view/status/include/10_system.js"
    replace_once(overview, "'require xwrt.acceleration as acceleration';",
                 "'require xwrt.acceleration as acceleration';\n'require xwrt.feedback as feedback';")
    replace_once(overview, "acceleration.load()\n", "acceleration.load(),\n\t\t\tfeedback.getTemperatures()\n")
    replace_once(overview, "\t\tfields.push(...acceleration.overviewRows", """\t\tfields.push(...feedback.temperatureRow(data[6]));
\t\tfields.push(...acceleration.overviewRows""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openwrt", type=Path)
    stage(parser.parse_args().openwrt.resolve())
