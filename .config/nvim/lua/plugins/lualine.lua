local function git_diff()
	local status = vim.b.gitsigns_status_dict
	if status then
		return { added = status.added, modified = status.changed, removed = status.removed }
	end
end

return {
	"nvim-lualine/lualine.nvim",
	dependencies = { "nvim-tree/nvim-web-devicons" },
	opts = {
		options = {
			globalstatus = true,
			section_separators = "",
			component_separators = "",
		},
		sections = {
			lualine_a = { "branch" },
			lualine_b = { { "diff", source = git_diff }, "diagnostics" },
			lualine_c = { { "filename", path = 1 } },
			lualine_x = { "encoding", "filetype" },
			lualine_y = { "progress", "location" },
			lualine_z = { "mode" },
		},
		extensions = { "neo-tree", "nvim-dap-ui" },
	},
}
