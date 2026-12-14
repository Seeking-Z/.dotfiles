local colors = require("colors")

-- 窄终端优先保留文件名、诊断和编码。
local function wide()
	return vim.o.columns >= 80
end

local function git_diff()
	local status = vim.b.gitsigns_status_dict
	if status then
		return { added = status.added, modified = status.changed, removed = status.removed }
	end
end

local function file_encoding()
	local encoding = vim.bo.fileencoding
	if vim.bo.buftype ~= "" then
		return ""
	end
	if encoding == "" then
		return "—"
	end
	return encoding:upper() .. (vim.bo.bomb and " BOM" or "")
end

local function mode_color(bg, fg)
	return { fg = fg or colors.ink, bg = bg, gui = "bold" }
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
					normal = { a = mode_color(colors.normal), b = "StatusLine", c = "StatusLine" },
					insert = { a = mode_color(colors.insert) },
					command = { a = mode_color(colors.command) },
					visual = { a = mode_color(colors.selection, colors.text) },
					replace = { a = mode_color(colors.error) },
					terminal = { a = mode_color(colors.teal) },
				},
				globalstatus = true,
				section_separators = "",
				component_separators = "",
			},
			sections = {
				lualine_a = { "mode" },
				lualine_b = { { "branch", cond = wide }, { "diff", source = git_diff, cond = wide } },
				lualine_c = {
					{ "filename", path = 1, symbols = { modified = "" }, color = { fg = colors.active } },
					{
						"%m",
						color = { fg = colors.command },
						cond = function()
							return vim.bo.modified
						end,
					},
				},
				lualine_x = { "diagnostics", { "filetype", colored = false, cond = wide } },
				lualine_y = { file_encoding, { "%3p%%", color = { fg = colors.muted }, cond = wide }, "location" },
				lualine_z = {},
			},
			extensions = { with_mode("neo-tree"), with_mode("nvim-dap-ui") },
		}
	end,
}
