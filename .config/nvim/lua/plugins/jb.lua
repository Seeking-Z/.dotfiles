local colors = require("colors")

-- 只给普通编辑窗口加焦点边框，保留文件树和浮窗自己的 winhighlight。
local function update_focus(event)
	local active = "WinSeparator:ActiveSeparator"
	if event.event == "WinLeave" then
		if vim.wo.winhighlight == active then
			vim.wo.winhighlight = ""
		end
	elseif vim.wo.winhighlight == "" and vim.bo.buftype == "" then
		vim.wo.winhighlight = active
	end
end

local function apply_highlights()
	local function set(groups, style)
		for name in groups:gmatch("%S+") do
			vim.api.nvim_set_hl(0, name, style)
		end
	end

	set("StatusLine", { fg = colors.text, bg = colors.bar })
	set("StatusLineNC", { fg = colors.muted, bg = colors.bar })
	set("LineNr", { fg = colors.muted })
	set("CursorLineNr", { fg = colors.active, bold = true })
	set("WinSeparator IblIndent NeoTreeIndentMarker", { fg = colors.surface })
	set("IblScope FloatBorder ActiveSeparator", { fg = colors.active })
	set("PmenuSel TelescopeSelection NeoTreeCursorLine", { fg = colors.active, bg = colors.surface, bold = true })
	set("TelescopeSelectionCaret", { fg = colors.active })

	set("NeoTreeNormal NeoTreeNormalNC NeoTreeSignColumn", { link = "ToolWindowFloatNormal" })
	set("NeoTreeFileName", { fg = colors.text })
	set("NeoTreeFileNameOpened", { fg = colors.active, bold = true })
	set("NeoTreeDotfile NeoTreeHiddenByName NeoTreeIgnored NeoTreeGitIgnored", { fg = colors.muted })

	set("NeoTreeGitAdded NeoTreeGitUntracked", { fg = colors.insert })
	set("NeoTreeGitModified NeoTreeGitRenamed", { fg = colors.normal })
	set("NeoTreeGitDeleted NeoTreeGitConflict", { fg = colors.error })
	for kind, color in pairs({
		Add = colors.insert,
		Untracked = colors.insert,
		Change = colors.normal,
		Changedelete = colors.normal,
		Delete = colors.error,
		Topdelete = colors.error,
	}) do
		for _, prefix in ipairs({ "GitSigns", "GitSignsStaged" }) do
			local name = prefix .. kind
			set(name .. " " .. name .. "Cul", { fg = color, bold = prefix == "GitSignsStaged" })
		end
	end

	set("DiagnosticError DiagnosticSignError DiagnosticVirtualTextError DapBreakpoint", { fg = colors.error })
	set("DiagnosticWarn DiagnosticSignWarn DiagnosticVirtualTextWarn DapStopped", { fg = colors.warning })
	set("DiagnosticUnderlineError", { sp = colors.error, undercurl = true })
	set("DiagnosticUnderlineWarn", { sp = colors.warning, undercurl = true })
	set("debugPC", { bg = colors.surface })
end

return {
	"nickkadutskyi/jb.nvim",
	lazy = false,
	priority = 1000,

	config = function()
		vim.opt.background = "dark"
		local group = vim.api.nvim_create_augroup("DotfilesHighlights", { clear = true })
		vim.api.nvim_create_autocmd({ "VimEnter", "WinEnter", "WinLeave" }, {
			group = group,
			callback = update_focus,
		})
		vim.api.nvim_create_autocmd("ColorScheme", {
			group = group,
			pattern = "jb",
			callback = apply_highlights,
		})
		vim.cmd.colorscheme("jb")
	end,
}
