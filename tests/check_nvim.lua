-- Run by test_nvim.py with isolated XDG directories and local, locked plugins.
local root = assert(vim.env.REVIEW_ROOT)
local plugins = assert(vim.env.REVIEW_NVIM_PLUGINS)
vim.opt.rtp:prepend(plugins .. "/nvim-treesitter")

local spec = dofile(root .. "/.config/nvim/lua/plugins/nvim-treesitter.lua")
local ts = require("nvim-treesitter")
assert(#ts.get_installed() == 0, "Test must start with an empty parser installation")
local warnings = {}
vim.notify = function(message) warnings[#warnings + 1] = message end
spec.config()
for _ = 1, 2 do
	local buf = vim.api.nvim_create_buf(true, false)
	vim.bo[buf].filetype = "cpp"
	vim.api.nvim_exec_autocmds("FileType", { buffer = buf })
end
assert(#warnings == 1 and warnings[1]:find(":Lazy build nvim%-treesitter"), "Missing parser must warn once")
local buf = vim.api.nvim_create_buf(true, false)
vim.bo[buf].filetype = "unknown_dotfiles_test"
vim.api.nvim_exec_autocmds("FileType", { buffer = buf })
assert(#warnings == 1, "Unsupported types should not warn")
assert(vim.treesitter.language.get_lang("jsonc") == "json", "JSONC must use the JSON parser")
assert(vim.treesitter.language.get_lang("sh") == "bash", "Shell files must use the Bash parser")

-- Exercise the actual build callback against failing async task results.
local installed, updated
local real_install, real_update = ts.install, ts.update
ts.install = function(languages)
	installed = languages
	return { wait = function() return false end }
end
ts.update = function() updated = true; return { wait = function() return true end } end
local ok, err = pcall(spec.build)
assert(not ok and tostring(err):find("installation failed"))
assert(not updated, "Failed installation must not be followed by an update")
ts.install = function() return { wait = function() error("fixture timeout") end } end
ok, err = pcall(spec.build)
assert(not ok and tostring(err):find("fixture timeout"))
ts.install = function() return { wait = function() return true end } end
ts.update = function() return { wait = function() return false end } end
ok, err = pcall(spec.build)
assert(not ok and tostring(err):find("update failed"))
for _, lang in ipairs(installed) do
	assert(vim.list_contains(ts.get_available(), lang), "Unsupported declared parser: " .. lang)
end
assert(vim.list_contains(installed, "cpp") and vim.list_contains(installed, "markdown_inline"))
-- Runtime lookup caches an absent directory; the build must refresh it after installation.
local fixture = "parser/dotfiles_fixture.so"
local new_runtime = vim.fn.stdpath("data") .. "/new-runtime"
vim.opt.rtp:prepend(new_runtime)
assert(#vim.api.nvim_get_runtime_file(fixture, false) == 0)
local dir = new_runtime .. "/parser"
vim.fn.mkdir(dir, "p")
vim.fn.writefile({}, dir .. "/dotfiles_fixture.so")
assert(#vim.api.nvim_get_runtime_file(fixture, false) == 0, "Fixture must reproduce the cached missing directory")
local real_add = vim.treesitter.language.add
vim.treesitter.language.add = function() return true end
ts.update = function() return { wait = function() return true end } end
spec.build()
vim.treesitter.language.add = real_add
assert(#vim.api.nvim_get_runtime_file(fixture, false) == 1, "New parser directory must be visible after the build")
ts.install, ts.update = real_install, real_update

local declared
package.loaded["mason-lspconfig"] = { setup = function(opts) declared = opts.ensure_installed end }
dofile(root .. "/.config/nvim/lua/plugins/mason-lspconfig.lua").config()
assert(vim.deep_equal(declared, { "lua_ls", "jsonls", "cssls", "bashls" }))

-- Load the real Hyprland callbacks, intercepting external commands.
local events, commands = {}, {}
hl = {
	on = function(name, callback) events[name] = callback end,
	exec_cmd = function(command) commands[#commands + 1] = command end,
}
dofile(root .. "/.config/hypr/modules/autostart.lua")
events["hyprland.start"]()
assert(vim.list_contains(commands, "systemctl --user start hyprpolkitagent.service"))
assert(not vim.list_contains(commands, "hyprpolkitagent"))
assert(vim.list_contains(commands, "systemctl --user start hyprland-session.target"), "F07 must remain unchanged")
print("Neovim failure paths and Hyprland command checks passed")
