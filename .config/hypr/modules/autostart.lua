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
	hl.exec_cmd("wl-copy")
	hl.exec_cmd("wl-paste --watch cliphist store")
	hl.exec_cmd("fcitx5")
	hl.exec_cmd("v2rayn")
	--	hl.exec_cmd("cc-switch")
	hl.exec_cmd("aria2c")
	-- Import the compositor's environment before starting user services or restoring panes.
	hl.exec_cmd([[
		"$HOME/.local/bin/scripts/desktop-session.sh" sync-environment || exit 1
		systemctl --user start --no-block hyprpolkitagent.service
		"$HOME/.local/bin/scripts/desktop-session.sh" boot &
		exec kitty -e sh -c 'if systemctl --user cat tmux.service >/dev/null 2>&1; then systemctl --user start tmux.service || exit 1; fi; exec tmux new-session -A -s main'
	]])
	hl.exec_cmd("echo 'Xft.dpi:144' | xrdb -merge")
end)

hl.on("hyprland.shutdown", function()
	os.execute("systemctl --user unset-environment DOTFILES_TMUX_DESKTOP_READY")
	-- Do not block the compositor while services may still be querying its IPC.
	os.execute("systemctl --user --no-block stop graphical-session.target")
end)
