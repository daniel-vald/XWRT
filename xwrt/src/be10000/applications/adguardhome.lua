module("luci.controller.xwrt_adguardhome", package.seeall)

local fs = require "nixio.fs"
local http = require "luci.http"
local uci = require "luci.model.uci".cursor()

function index()
	entry({"admin", "services", "adguardhome"}, call("open_dashboard"), _("AdGuard Home"), 25)
end

function open_dashboard()
	local dashboard = uci:get("luci", "main", "adguardhome_url")
	if dashboard and dashboard:match("^https://[%w%.%-]+:%d+/adguard%-home/$") then
		http.redirect(dashboard)
		return
	end

	local request_host = http.getenv("HTTP_HOST") or ""
	local host = request_host:match("^(%[[%x:%.]+%]):?%d*$")
		or request_host:match("^([%w%.%-]+):%d+$")
		or request_host:match("^([%w%.%-]+)$")
	if not host then
		http.status(400, "Bad Request")
		return
	end

	local config = fs.readfile("/etc/adguardhome/AdGuardHome.yaml") or ""
	local section = ("\n" .. config .. "\nend:"):match("\nhttp:%s*\n(.-)\n%S") or ""
	local port = tonumber(("\n" .. section):match("\n +address:[^\n]*:(%d+)"))
	if not port or port < 1 or port > 65535 then
		port = 3000
	end
	http.redirect(("http://%s:%d/"):format(host, port))
end
