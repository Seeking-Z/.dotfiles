return {
	"nickkadutskyi/jb.nvim",
	lazy = false,
	priority = 1000,

	config = function()
		vim.opt.background = "dark"
		vim.api.nvim_create_autocmd("ColorScheme", {
			pattern = "jb",
			callback = function()
				for _, name in ipairs({ "NeoTreeNormal", "NeoTreeNormalNC", "NeoTreeSignColumn" }) do
					vim.api.nvim_set_hl(0, name, { link = "ToolWindowFloatNormal" })
				end
			end,
		})
		vim.cmd.colorscheme("jb")
	end,
}
