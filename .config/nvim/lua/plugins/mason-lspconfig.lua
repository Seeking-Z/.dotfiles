return {
    "williamboman/mason-lspconfig.nvim",

    dependencies = {
        "williamboman/mason.nvim",
        "neovim/nvim-lspconfig",
    },

    config = function()
        require("mason-lspconfig").setup({
            ensure_installed = { "lua_ls", "jsonls", "cssls", "bashls" },
        })
    end,
}
