local parsers = {
	"bash", "c", "cpp", "css", "html", "javascript", "json", "lua",
	"markdown", "markdown_inline", "scss", "yaml",
}

return {
	"nvim-treesitter/nvim-treesitter",
	lazy = false,

	build = function()
		local ts = require("nvim-treesitter")
		ts.setup()
		-- The main branch installs asynchronously and returns false on download/build failures.
		assert(ts.install(parsers):wait(300000), "Parser installation failed; check :messages and retry :Lazy build nvim-treesitter")
		assert(ts.update():wait(300000), "Parser update failed; check :messages and retry :Lazy build nvim-treesitter")
		-- On a cold start Neovim may cache runtime paths before site/ exists.
		vim.o.runtimepath = vim.o.runtimepath
		for _, lang in ipairs(parsers) do
			local ok, err = vim.treesitter.language.add(lang)
			assert(ok, "Cannot load parser " .. lang .. ": " .. tostring(err))
		end
	end,

	config = function()
		require("nvim-treesitter").setup()
		vim.treesitter.language.register("json", "jsonc")
		vim.treesitter.language.register("bash", "sh")
		local supported = {}
		local warned = {}
		for _, lang in ipairs(parsers) do
			supported[lang] = true
		end

		vim.api.nvim_create_autocmd("FileType", {
			group = vim.api.nvim_create_augroup("DotfilesTreesitter", { clear = true }),
			callback = function(event)
				local lang = vim.treesitter.language.get_lang(vim.bo[event.buf].filetype)

				if not lang then
					return
				end

				local ok, err = pcall(vim.treesitter.start, event.buf, lang)
				if not ok and supported[lang] and not warned[lang] then
					warned[lang] = true
					vim.notify(
						"Treesitter (" .. lang .. "): " .. tostring(err)
							.. "\nRun :Lazy build nvim-treesitter, wait for success, then reopen the file.",
						vim.log.levels.WARN
					)
				end
			end,
		})
	end,
}
