include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-xwrt-nfc
PKG_VERSION:=1.0.0
PKG_RELEASE:=5
PKG_LICENSE:=GPL-2.0-only
PKG_MAINTAINER:=DV
PKG_BUILD_DEPENDS:=luci-base/host

include $(INCLUDE_DIR)/package.mk

define Package/luci-app-xwrt-nfc
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=NFC on Xiaomi Router 10000
  DEPENDS:=+luci-base +rpcd-mod-ucode +ucode-mod-fs +ucode-mod-uci +kmod-i2c-core
endef

define Package/luci-app-xwrt-nfc/conffiles
/etc/config/xwrt_nfc
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)
	$(CP) ./src/tag.c ./po/ru.po $(PKG_BUILD_DIR)/
endef

define Build/Compile
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -Wall -Wextra -Werror \
		-o $(PKG_BUILD_DIR)/xwrt-nfc-tag $(PKG_BUILD_DIR)/tag.c $(TARGET_LDFLAGS)
	$(STAGING_DIR_HOSTPKG)/bin/po2lmo $(PKG_BUILD_DIR)/ru.po $(PKG_BUILD_DIR)/xwrt-nfc.ru.lmo
endef

define Package/luci-app-xwrt-nfc/install
	$(CP) ./files/. $(1)/
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/xwrt-nfc-tag $(1)/usr/libexec/
	$(INSTALL_DIR) $(1)/usr/lib/lua/luci/i18n
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/xwrt-nfc.ru.lmo $(1)/usr/lib/lua/luci/i18n/
endef

$(eval $(call BuildPackage,luci-app-xwrt-nfc))
