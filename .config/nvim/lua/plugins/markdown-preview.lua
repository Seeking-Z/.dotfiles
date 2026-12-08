return {
	"iamcco/markdown-preview.nvim",

	ft = "markdown",

	build = "cd app && npm install",

	config = function()
		vim.g.mkdp_auto_start = 0
		vim.g.mkdp_auto_close = 1

		local preview_options = vim.g.mkdp_preview_options
		preview_options.sync_scroll_type = "relative"
		vim.g.mkdp_preview_options = preview_options

		vim.g.mkdp_refresh_slow = 0

		vim.keymap.set("n", "<leader>pm", "<cmd>MarkdownPreview<CR>")
	end,
}
