include $(TOPDIR)/rules.mk

PKG_NAME:=xwrt-home
PKG_VERSION:=6.18.67
PKG_RELEASE:=1

include $(INCLUDE_DIR)/package.mk

# Retain the verified upstream application binaries byte for byte.
RSTRIP:=:
STRIP:=:

define Build/Prepare
	true
endef

define Build/Compile
endef

define Package/xwrt-home
  SECTION:=base
  CATEGORY:=Base system
  TITLE:=XWRT home settings for Xiaomi BE10000
  MAINTAINER:=DV
  DEPENDS:=+luci-nginx +luci-theme-bootstrap +luci-i18n-base-ru +luci-i18n-firewall-ru \
	+luci-app-ddns +luci-app-ttyd +luci-i18n-ttyd-ru +zsh
endef

define Package/luci-app-openclash
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=OpenClash
  VERSION:=0.48.002
  MAINTAINER:=vernesong
  DEPENDS:=+luci-compat +luci-lua-runtime +dnsmasq-full +bash +curl +ca-bundle +ip-full +ruby +ruby-yaml +kmod-tun +kmod-nft-tproxy +unzip +mihomo
endef

define Package/mihomo
  SECTION:=net
  CATEGORY:=Network
  TITLE:=Mihomo Meta
  VERSION:=1.19.35-r1
  LICENSE:=GPL-3.0-only
  DEPENDS:=+ca-bundle
endef

define Package/adguardhome
  SECTION:=net
  CATEGORY:=Network
  TITLE:=AdGuard Home
  VERSION:=1.0.2-r1
  LICENSE:=GPL-3.0-only
  DEPENDS:=+ca-bundle +luci-lua-runtime
endef

define Package/ttyd
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=XWRT terminal for authenticated LuCI sessions
  MAINTAINER:=DV
  LICENSE:=MIT
  VERSION:=1.7.7_p2-r1
  DEPENDS:=+tmux +ubus
endef

define Package/ttyd/conffiles
/etc/config/ttyd
/etc/dv-ttyd.tmux.conf
endef

define Package/luci-app-openclash/conffiles
/etc/config/openclash
/etc/openclash/custom/
endef

define InstallPayload
define Package/$(1)/install
	$$(CP) ./payload/$(1)/. $$(1)/
endef
endef

XWRT_PACKAGES:=xwrt-home luci-app-openclash mihomo adguardhome ttyd
$(foreach p,$(XWRT_PACKAGES),$(eval $(call InstallPayload,$(p))))
$(foreach p,$(XWRT_PACKAGES),$(eval $(call BuildPackage,$(p))))
