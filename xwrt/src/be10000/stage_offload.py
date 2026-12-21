#!/usr/bin/env python3
"""Integrate the BE10000 PPE and Wi-Fi offload stack before OpenWrt builds."""

import argparse
import hashlib
from pathlib import Path
import shutil

from board import BOARD_SOURCE, HERE, OPENWRT, TARGET, insert


REGDB_SHA256 = "da8b6c97c265c07148f54e8f7b526a9e6547ad4ce5ad963ffd96f9c82d9f6a4e"


def stage(openwrt, donor, regdb):
    if (openwrt / ".xwrt-openwrt-revision").read_text().strip() != OPENWRT:
        raise ValueError("Unexpected OpenWrt revision")
    if (donor / ".xwrt-donor-revision").read_text().strip() != BOARD_SOURCE:
        raise ValueError("Unexpected Direct Switch source revision")
    regdb_data = regdb.read_bytes()
    if hashlib.sha256(regdb_data).hexdigest() != REGDB_SHA256:
        raise ValueError("Unexpected QCN9274 HW2 regulatory database")

    target = openwrt / TARGET
    mac80211 = openwrt / "package/kernel/mac80211"
    donor_patches = donor / "package/kernel/mac80211/patches"
    donor_kernel = donor / "target/linux"
    wifi_patches = mac80211 / "patches"
    kernel_patch = target / "patches-6.18/9900-xwrt-integrate-ppe-direct-switch.patch"
    if kernel_patch.exists():
        raise ValueError("Direct Switch is already staged")

    # Keep the official cfg80211/mac80211 and nl80211 API used by hostapd.
    # Stage only the donor ath12k series and its build/ath dependencies.
    wext_name = "230-wext_nlevent_flush_netns_backport.patch"
    wext = (wifi_patches / "build" / wext_name).read_bytes()
    sysfs_path = "150-sysfs-backport.patch"
    sysfs = (donor_patches / "build" / sysfs_path).read_text().replace("7,0,0", "6,18,65")

    ath = mac80211 / "ath.mk"
    selection = "config-$(call config_package,ath12k) += ATH12K"
    ath_recipe = insert(ath.read_text(), selection, selection + """
ifdef CONFIG_PACKAGE_kmod-ath12k
  config-$(CONFIG_TARGET_qualcommbe) += ATH12K_PPE_DS_SUPPORT
endif""")
    dependencies = "+kmod-qcom-qmi-helpers +@DRIVER_11BE_SUPPORT \\"
    ath_recipe = insert(ath_recipe, dependencies,
                        dependencies + "\n  +TARGET_qualcommbe:kmod-qcom-ppe \\")
    recipe = mac80211 / "Makefile"
    mac_recipe = insert(recipe.read_text(), "PKG_RELEASE:=22\n", "PKG_RELEASE:=73\n")
    mac_recipe = insert(mac_recipe, 'CFLAGS_MODULE="', 'EXTRA_CFLAGS="')
    netdevices = openwrt / "package/kernel/linux/modules/netdevices.mk"
    ppe_dependencies = "DEPENDS:=@TARGET_qualcommbe +kmod-libphy +kmod-pcs-qcom-ipq9574"
    net_recipe = insert(netdevices.read_text(), ppe_dependencies, ppe_dependencies + " +kmod-nf-flow")
    hwmon = openwrt / "package/kernel/linux/modules/hwmon.mk"
    hwmon.write_text(insert(hwmon.read_text(), "$(call AutoProbe,emc2305)",
                            "$(call AutoLoad,60,emc2305,1)"))

    shutil.copyfile(HERE / "ppe-direct-switch.patch", kernel_patch)
    affinity_patch = donor_kernel / "generic/pending-6.18/779-irq-export-irq_can_set_affinity.patch"
    shutil.copyfile(affinity_patch, kernel_patch.with_name("9901-xwrt-irq-export-irq-can-set-affinity.patch"))
    nand_patch = donor_kernel / "generic/backport-6.18/442-v6.19-mtd-spinand-esmt-f50d2g41ka-qpic-id.patch"
    shutil.copyfile(nand_patch, kernel_patch.with_name("9902-xwrt-esmt-qpic-id.patch"))
    clocks = "9903-xwrt-keep-qca8k-access-clocks-on.patch"
    shutil.copyfile(HERE / clocks, kernel_patch.with_name(clocks))
    donor_config = (donor_kernel / "qualcommbe/config-6.18").read_text().splitlines()
    cma = [line for line in donor_config if "CONFIG_CMA" in line or "CONFIG_DMA_CMA" in line]
    with (target / "config-6.18").open("a") as config:
        for symbol in ("NET_DSA_TAG_RTL837X_8021AD", "NET_DSA_TAG_RTL9303_8021AD",
                       "NF_CONNTRACK_CHAIN_EVENTS", "NF_NAT_FULLCONE"):
            config.write(f"# CONFIG_{symbol} is not set\n")
        config.write("\n".join(cma) + "\n")
        # arm64 gates kexec_load on PM_SLEEP_SMP, which suspend selects.
        config.write("CONFIG_SUSPEND=y\nCONFIG_FW_CACHE=y\n")
    for group in ("build", "ath", "ath12k"):
        shutil.rmtree(wifi_patches / group)
        shutil.copytree(donor_patches / group, wifi_patches / group)
    for patch in ("601-mac80211-prepare-drivers-for-ap-vlan-station-moves.patch",
                  "602-mac80211-sync-AP-VLAN-tx-encap-when-the-AP-starts.patch"):
        shutil.copyfile(donor_patches / "subsys" / patch, wifi_patches / "subsys" / patch)
    build = wifi_patches / "build"
    (build / wext_name).write_bytes(wext)
    (build / sysfs_path).write_text(sysfs)
    (build / "160-backports-sockaddr_unsized-is-in-6.18.57.patch").unlink()
    for patch in ("990-xwrt-remove-unused-qmi-device.patch",
                  "991-xwrt-ath12k-queue-host-cap-once.patch"):
        shutil.copyfile(HERE / patch, wifi_patches / "ath12k" / patch)
    ath.write_text(ath_recipe)
    recipe.write_text(mac_recipe)
    netdevices.write_text(net_recipe)
    defaults = openwrt / "files/etc/uci-defaults"
    defaults.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "ppe-offload-defaults.sh", defaults / "97-xwrt-ppe-offload")
    firmware = openwrt / "files/lib/firmware/ath12k/QCN9274/hw2.0"
    firmware.mkdir(parents=True, exist_ok=True)
    (firmware / "regdb.bin").write_bytes(regdb_data)
    for source, destination, mode in (
        ("leds.sh", "etc/board.d/01-xwrt-be10000-leds", 0o755),
        ("factory-pwm.init", "etc/init.d/factory-pwm", 0o755),
        ("factory_pwm", "etc/config/factory_pwm", 0o644),
        ("pwm.sh", "usr/libexec/xwrt-be10000-pwm", 0o755),
    ):
        dest = openwrt / "files" / destination
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / "hardware" / source, dest)
        dest.chmod(mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openwrt", type=Path)
    parser.add_argument("donor", type=Path)
    parser.add_argument("regdb", type=Path)
    args = parser.parse_args()
    stage(args.openwrt.resolve(), args.donor.resolve(), args.regdb.resolve())
