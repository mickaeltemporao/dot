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
    "zk-org/zk-nvim",
    config = function()
      require("zk").setup({
        picker = "select",
        lsp = {
          config = {
            cmd = { "zk", "lsp" },
            name = "zk",
          },
          auto_attach = { enabled = true, filetypes = { "markdown" } },
        },
      })

      local opts = { noremap = true, silent = false }
      -- Follow link under cursor with Enter (in normal mode)
      vim.keymap.set("n", "<CR>", vim.lsp.buf.definition, opts)
      -- Create a new note from visual selection and insert link
      vim.keymap.set("v", "<CR>", ":'<,'>ZkNewFromTitleSelection<CR>", opts)
      -- Quick note creation, search & backlinks
      vim.keymap.set("n", "<leader>zn", "<Cmd>ZkNew { title = vim.fn.input('Title: ') }<CR>", opts)
      vim.keymap.set("n", "<leader>zf", "<Cmd>ZkNotes { sort = { 'modified' } }<CR>", opts)
      vim.keymap.set("n", "<leader>zb", "<Cmd>ZkBacklinks<CR>", opts)
    end,
  },
  {
    "MeanderingProgrammer/render-markdown.nvim",
    dependencies = { "nvim-treesitter/nvim-treesitter" },
    ft = { "markdown" },
    opts = {},
  },
})

-- Rename current note and update all links across markdown files
vim.api.nvim_create_user_command("ZkRename", function()
  local old_path = vim.api.nvim_buf_get_name(0)
  local old_name = vim.fn.fnamemodify(old_path, ":t")
  local dir = vim.fn.fnamemodify(old_path, ":h")

  vim.ui.input({ prompt = "New filename: ", default = old_name }, function(new_name)
    if not new_name or new_name == "" or new_name == old_name then
      return
    end
    if not new_name:match("%.md$") then
      new_name = new_name .. ".md"
    end

    local new_path = dir .. "/" .. new_name

    vim.cmd("silent! vimgrep /" .. vim.fn.escape(old_name, "/.") .. "/gj **/*.md")
    if #vim.fn.getqflist() > 0 then
      vim.cmd("cfdo %s/" .. vim.fn.escape(old_name, "/.") .. "/" .. vim.fn.escape(new_name, "/") .. "/ge | update")
    end

    vim.fn.rename(old_path, new_path)
    vim.cmd("edit " .. vim.fn.fnameescape(new_path))
    vim.cmd("silent! bdelete " .. vim.fn.bufnr(old_path))
  end)
end, {})
