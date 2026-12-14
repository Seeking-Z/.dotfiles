local function git_diff()
	local status = vim.b.gitsigns_status_dict
	if status then
		return { added = status.added, modified = status.changed, removed = status.removed }
	end
end

local function file_encoding()
	local encoding = vim.bo.fileencoding
	return (encoding ~= "" and encoding or vim.o.encoding):upper()
end

local function mode_color(bg)
	return { fg = "#191a1c", bg = bg, gui = "bold" }
end

-- 文件树和调试窗口的默认扩展会占用最左侧的模式栏。
local function with_mode(name)
	local extension = vim.deepcopy(require("lualine.extensions." .. name))
	extension.sections.lualine_b = extension.sections.lualine_a
	extension.sections.lualine_a = { "mode" }
	return extension
end

return {
	"nvim-lualine/lualine.nvim",
	dependencies = { "nvim-tree/nvim-web-devicons" },
	opts = function()
		return {
			options = {
				theme = {
					normal = { a = mode_color("#6ca6f7"), b = "StatusLine", c = "StatusLine" },
					insert = { a = mode_color("#83c78a") },
					command = { a = mode_color("#f1a66a") },
					visual = { a = mode_color("#bd9af7") },
					replace = { a = mode_color("#fa777d") },
					terminal = { a = mode_color("#60c6cc") },
				},
				globalstatus = true,
				section_separators = "",
				component_separators = "",
			},
			sections = {
				lualine_a = { "mode" },
				lualine_b = { "branch", { "diff", source = git_diff }, "diagnostics" },
				lualine_c = { { "filename", path = 1 } },
				lualine_x = { "filetype" },
				lualine_y = { file_encoding, "%3p%%", "location" },
				lualine_z = {},
			},
			extensions = { with_mode("neo-tree"), with_mode("nvim-dap-ui") },
		}
	end,
}
