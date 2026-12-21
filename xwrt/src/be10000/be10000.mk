define Build/xwrt-ram-fit
	cp $(KDIR)/image-$(DEVICE_DTS).dtb $@.ram.dtb
	fdtput -t s $@.ram.dtb /chosen bootargs-append ' cma=320M'
	fdtput $@.ram.dtb /chosen xwrt,ram-test
	$(TOPDIR)/scripts/mkits.sh -D xiaomi_be10000 -o $@.its -k $@ -d $@.ram.dtb \
		-C lzma -a 0x70000000 -e 0x70000000 -c config@al02-c4 -A arm64 -v $(LINUX_VERSION)
	$(call Build/fit-image,)
endef

define Device/xiaomi_be10000
	$(call Device/FitImage)
	KERNEL_INITRAMFS := kernel-bin | check-size 64m | lzma | xwrt-ram-fit
	KERNEL_IN_UBI := 1
	DEVICE_VENDOR := Xiaomi
	DEVICE_MODEL := BE10000
	DEVICE_DTS := ipq9570-be10000
	DEVICE_DTS_CONFIG := config@al02-c4
	SOC := ipq9570
	BLOCKSIZE := 128k
	PAGESIZE := 2048
	DEVICE_PACKAGES := ipq-wifi-xiaomi_be10000 kmod-ath12k ath12k-firmware-qcn9274 \
		kmod-hwmon-emc2305 kmod-hwmon-lm63 kmod-leds-pwm kmod-phy-aquantia \
		kmod-sfp kmod-usb-storage kmod-fs-ext4 block-mount
endef
TARGET_DEVICES += xiaomi_be10000
