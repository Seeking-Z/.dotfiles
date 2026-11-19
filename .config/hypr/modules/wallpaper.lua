local generation = 0

local function restore()
	hl.exec_cmd('python3 "$HOME/.local/bin/scripts/restore-wallpaper.py"')
end

local function schedule_restore()
	generation = generation + 1
	local scheduled_generation = generation
	hl.timer(function()
		if scheduled_generation == generation then
			restore()
		end
	end, { timeout = 1000, type = "oneshot" })
end

hl.on("hyprland.start", function()
	-- The login restore also covers outputs detected before the start event.
	generation = generation + 1
	restore()
end)
hl.on("monitor.added", schedule_restore)
hl.on("monitor.removed", schedule_restore)
