-- Explicit network check; invoked only by check_nvim_cold.py, never unittest discovery.
local root, plugins = assert(vim.env.REVIEW_ROOT), assert(vim.env.REVIEW_NVIM_PLUGINS)
for _, name in ipairs({ "mason.nvim", "mason-lspconfig.nvim", "nvim-lspconfig", "cmp-nvim-lsp", "conform.nvim", "nvim-treesitter" }) do
	vim.opt.rtp:prepend(plugins .. "/" .. name)
end
local function config(name)
	dofile(root .. "/.config/nvim/lua/plugins/" .. name .. ".lua").config()
end
local function wait_for(timeout, predicate, description)
	assert(vim.wait(timeout, predicate, 100), "Timed out: " .. description)
end

config("mason")
local registry = require("mason-registry")
local refreshed, refresh_ok = false, false
registry.refresh(function(ok) refreshed, refresh_ok = true, ok end)
wait_for(120000, function() return refreshed end, "Mason registry refresh")
assert(refresh_ok, "Mason registry download failed (check network/proxy access)")
local failed = {}
registry:on("package:install:failed", function(pkg) failed[#failed + 1] = pkg.name end)

-- This plugin intentionally suppresses ensure_installed in headless mode.
-- Simulate an interactive startup while retaining all real install operations.
require("mason-core.platform").is_headless = false
config("nvim-lspconfig")
config("mason-lspconfig")
local packages = { "lua-language-server", "json-lsp", "css-lsp", "bash-language-server", "stylua", "prettier" }
for _, name in ipairs({ "stylua", "prettier" }) do
	registry.get_package(name):install()
end
wait_for(300000, function()
	if #failed > 0 then return true end
	for _, name in ipairs(packages) do
		if not registry.is_installed(name) then return false end
	end
	return true
end, "Mason tools")
assert(#failed == 0, "Mason installation failed: " .. table.concat(failed, ", "))
print("Six Mason tools installed in empty data directory")

local spec = dofile(root .. "/.config/nvim/lua/plugins/nvim-treesitter.lua")
spec.build()
spec.build() -- repeat initialization against the same isolated installation
spec.config()
config("conform")
local project = vim.env.REVIEW_TMP .. "/project"
vim.fn.mkdir(project .. "/.git", "p")
local samples = {
	{ "test.lua", "lua", "local x={1,2}\nreturn x", "lua_ls", "stylua" },
	{ "test.json", "json", '{"a":1,"b":[2,3]}', "jsonls", "prettier" },
	{ "test.css", "css", "body{color:red}", "cssls", "prettier" },
	{ "test.sh", "sh", "#!/bin/bash\nprintf '%s\\n' hello", "bashls" },
	{ "test.cpp", "cpp", "int main(){return 0;}", "clangd", "clang_format" },
}
local conform = require("conform")
for _, sample in ipairs(samples) do
	local path = project .. "/" .. sample[1]
	vim.fn.writefile(vim.split(sample[3], "\n", { plain = true }), path)
	vim.cmd.edit(vim.fn.fnameescape(path))
	local buf = vim.api.nvim_get_current_buf()
	vim.bo[buf].filetype = sample[2]
	vim.api.nvim_exec_autocmds("FileType", { buffer = buf })
	wait_for(30000, function()
		for _, client in ipairs(vim.lsp.get_clients({ bufnr = buf, name = sample[4] })) do
			if client.initialized then return true end
		end
		return false
	end, sample[4] .. " attaching")
	assert(vim.treesitter.highlighter.active[buf], "No highlighter for " .. sample[2])
	if sample[5] then
		assert(conform.get_formatter_info(sample[5], buf).available, "Formatter unavailable: " .. sample[5])
		local before = table.concat(vim.api.nvim_buf_get_lines(buf, 0, -1, false), "\n")
		local format_error
		conform.format({ bufnr = buf, formatters = { sample[5] }, lsp_format = "never", timeout_ms = 10000 },
			function(err) format_error = err end)
		assert(not format_error, vim.inspect(format_error))
		assert(table.concat(vim.api.nvim_buf_get_lines(buf, 0, -1, false), "\n") ~= before, "Formatter did not change sample")
		vim.bo[buf].modified = false
	end
	print(sample[4] .. " attached; parser/highlighter and configured formatter checked")
end

local more = {
	{ "c", "c", "int main(void) { return 0; }" },
	{ "html", "html", "<p>hello</p>" },
	{ "javascript", "javascript", "const x = 1;" },
	{ "markdown", "markdown", "# Heading\n\n**hello**" },
	{ "scss", "scss", "$color: red;\nbody { color: $color; }" },
	{ "yaml", "yaml", "key: value" },
	{ "jsonc", "json", '// comment\n{"key": 1}' },
}
for _, sample in ipairs(more) do
	local buf = vim.api.nvim_create_buf(true, false)
	vim.api.nvim_buf_set_lines(buf, 0, -1, false, vim.split(sample[3], "\n", { plain = true }))
	vim.bo[buf].filetype = sample[1]
	vim.api.nvim_exec_autocmds("FileType", { buffer = buf })
	local parser = assert(vim.treesitter.get_parser(buf, sample[2]))
	assert(not parser:parse()[1]:root():has_error(), "Parse error for " .. sample[1])
	assert(vim.treesitter.highlighter.active[buf], "No highlighter for " .. sample[1])
end
assert(vim.treesitter.language.add("markdown_inline"))
vim.lsp.stop_client(vim.lsp.get_clients(), true)
print("Cold-start checks passed: LSPs, formatters, parsers, JSONC, repeat build")
