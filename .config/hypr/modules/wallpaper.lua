-- Restart wallpaper rendering after outputs settle, including unplug/replug.
-- Only the newest event's timer restores; older timers expire without work.
-- Hyprland 0.56 removes fired oneshot timers, so they cannot be rearmed.
local generation = 0

local function schedule_restore()
	generation = generation + 1
	local scheduled_generation = generation
	hl.timer(function()
		if scheduled_generation == generation then
			hl.exec_cmd('python3 "$HOME/.local/bin/scripts/restore-wallpaper.py"')
		end
	end, { timeout = 1000, type = "oneshot" })
end

hl.on("hyprland.start", schedule_restore)
hl.on("monitor.added", schedule_restore)
hl.on("monitor.removed", schedule_restore)
