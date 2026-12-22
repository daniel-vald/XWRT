#!/usr/bin/env python3
"""Stage the r83 ath12k patches in the R17 OpenWrt build tree."""

import argparse
from pathlib import Path
import shutil


def stage(tree):
    previous = tree / '.xwrt-r10-staged'
    if not previous.is_file():
        raise ValueError('Expected the staged R17 OpenWrt tree')
    mac80211 = tree / 'package/kernel/mac80211'
    recipe = mac80211 / 'Makefile'
    source = recipe.read_text()
    if source.count('PKG_RELEASE:=82\n') != 1:
        raise ValueError('Expected the R17 mac80211 release')
    patches = sorted(Path(__file__).parent.glob('93[345]-ath12k-*.patch'))
    if len(patches) != 3:
        raise ValueError('Expected all three R18 ath12k patches')
    destination = mac80211 / 'patches/ath12k'
    if any((destination / patch.name).exists() for patch in patches):
        raise ValueError('R18 ath12k patches have already been staged')
    for patch in patches:
        shutil.copyfile(patch, destination / patch.name)
    recipe.write_text(source.replace('PKG_RELEASE:=82\n', 'PKG_RELEASE:=83\n'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('openwrt', type=Path)
    stage(parser.parse_args().openwrt)
