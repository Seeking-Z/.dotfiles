-------------------
---- AUTOSTART ----
-------------------

-- See https://wiki.hypr.land/Configuring/Basics/Autostart/

-- Autostart necessary processes (like notifications daemons, status bars, etc.)
-- Or execute your favorite apps at launch like this:
--
hl.on("hyprland.start", function()
	-- hl.exec_cmd(terminal)
	-- hl.exec_cmd("nm-applet")
	-- hl.exec_cmd("swaync")
	hl.exec_cmd("waybar")
	hl.exec_cmd("systemctl --user start hyprpolkitagent.service")
	hl.exec_cmd("wl-copy")
	hl.exec_cmd("wl-paste --watch cliphist store")
	hl.exec_cmd("fcitx5")
	hl.exec_cmd("v2rayn")
	--	hl.exec_cmd("cc-switch")
	hl.exec_cmd("aria2c")
	hl.exec_cmd('"$HOME/.local/bin/scripts/desktop-session.sh" boot')
	hl.exec_cmd("echo 'Xft.dpi:144' | xrdb -merge")
	hl.exec_cmd("systemctl --user start hyprland-session.target")
end)

hl.on("hyprland.shutdown", function()
	-- Do not block the compositor while services may still be querying its IPC.
	os.execute("systemctl --user --no-block stop hyprland-session.target")
end)
