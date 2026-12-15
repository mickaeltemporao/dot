require("config")

-- Bootstrap lazy.nvim
local lazypath = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"
if not (vim.uv or vim.loop).fs_stat(lazypath) then
  vim.fn.system({
    "git",
    "clone",
    "--filter=blob:none",
    "https://github.com/folke/lazy.nvim.git",
    "--branch=stable",
    lazypath,
  })
end
vim.opt.rtp:prepend(lazypath)

vim.g.mapleader = " "
vim.g.maplocalleader = " "

-- Basic sensible defaults
vim.opt.number = true
vim.opt.wrap = true
vim.opt.linebreak = true
vim.opt.conceallevel = 2
vim.opt.termguicolors = true
vim.opt.clipboard = "unnamedplus"

require("lazy").setup({
  {
    dir = "~/Documents/code/medallion.nvim",
    lazy = false,
    priority = 1000,
    config = function()
      vim.cmd.colorscheme("medallion")
    end,
  },
  {
    "MeanderingProgrammer/render-markdown.nvim",
    dependencies = { "nvim-treesitter/nvim-treesitter" },
    ft = { "markdown" },
    opts = {},
  },
})
