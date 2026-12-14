-- Hyprland configuration

local modules = {
	"monitors",
	"my_programs",
	"autostart",
	"wallpaper",
	"environment_variables",
	"permissions",
	"look_and_feel",
	"misc",
	"input",
	"keybindings",
	"sandbox",
	"windows_and_workspaces",
}

local failures = {}
for _, module in ipairs(modules) do
	local status, value = pcall(require, "modules." .. module)

	if status then
		print("successfully loaded module: " .. module)
	else
		table.insert(failures, module)
		print("failed to load module: " .. module)
		print(value)
	end
end

if os.getenv("DOTFILES_VERIFY_HYPRLAND") == "1" and #failures > 0 then
	error("Failed Hyprland modules: " .. table.concat(failures, ", "))
end
