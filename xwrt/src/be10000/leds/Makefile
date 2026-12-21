include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-xwrt-leds
PKG_VERSION:=1.1.0
PKG_RELEASE:=5
PKG_LICENSE:=GPL-2.0-only
PKG_MAINTAINER:=DV
PKG_BUILD_DEPENDS:=luci-base/host
PKGARCH:=all

include $(INCLUDE_DIR)/package.mk

define Package/luci-app-xwrt-leds
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=Indicator settings for Xiaomi Router 10000
  DEPENDS:=+luci-mod-system
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)
	$(CP) ./po/ru.po $(PKG_BUILD_DIR)/
endef

define Build/Compile
	$(STAGING_DIR_HOSTPKG)/bin/po2lmo $(PKG_BUILD_DIR)/ru.po $(PKG_BUILD_DIR)/xwrt-leds.ru.lmo
endef

define Package/luci-app-xwrt-leds/install
	$(CP) ./files/. $(1)/
	$(INSTALL_DIR) $(1)/usr/lib/lua/luci/i18n
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/xwrt-leds.ru.lmo $(1)/usr/lib/lua/luci/i18n/
endef

$(eval $(call BuildPackage,luci-app-xwrt-leds))
