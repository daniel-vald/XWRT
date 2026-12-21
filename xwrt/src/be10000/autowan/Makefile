include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-autowan
PKG_VERSION:=1.0.0
PKG_RELEASE:=5
PKG_LICENSE:=GPL-2.0-only
PKG_MAINTAINER:=DV

include $(INCLUDE_DIR)/package.mk

define Package/luci-app-autowan
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=Automatic WAN port selection for Xiaomi BE10000
  DEPENDS:=+luci-mod-network +ip-full
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)
	$(CP) ./src/probe.c $(PKG_BUILD_DIR)/
endef

define Build/Compile
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -Wall -Wextra -Werror \
		-o $(PKG_BUILD_DIR)/xwrt-wan-probe $(PKG_BUILD_DIR)/probe.c $(TARGET_LDFLAGS)
endef

define Package/luci-app-autowan/install
	$(CP) ./files/. $(1)/
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/xwrt-wan-probe $(1)/usr/libexec/
endef

$(eval $(call BuildPackage,luci-app-autowan))
