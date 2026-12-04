local map = vim.keymap.set

-- Escape mappings
map({ "i", "v", "c" }, "<CapsLock>", "<Esc>", { desc = "Caps Lock to Escape" })
map({ "i", "v", "c" }, "<Caps_Lock>", "<Esc>", { desc = "Caps Lock to Escape" })
map("i", "jk", "<Esc>", { desc = "Fast escape using jk" })
map("i", "kj", "<Esc>", { desc = "Fast escape using kj" })
map("i", "jj", "<Esc>", { desc = "Fast escape using double j" })
map("i", "fd", "<Esc>", { desc = "Fast escape using left hand fd" })
map("i", "df", "<Esc>", { desc = "Fast escape using left hand df" })
map("i", ";;", "<Esc>", { desc = "Fast escape using double semicolon" })
map("i", ",,", "<Esc>", { desc = "Fast escape using double comma" })

-- Clear search highlights
map("n", "<leader>nh", ":nohlsearch<CR>", { desc = "Clear search highlight" })
map("n", "<Esc>", "<cmd>nohlsearch<CR>")

-- Documentation hover (press gh to open docs)
map("n", "gh", vim.lsp.buf.hover, { desc = "Hover Documentation" })

-- Show completions dropdown on gp
map("n", "gp", function()
  local col = vim.fn.col(".")
  local line_len = #vim.fn.getline(".")
  if col >= line_len then
    vim.cmd("startinsert!")
  else
    vim.cmd("startinsert")
  end
  local ok, cmp = pcall(require, "cmp")
  if ok then
    cmp.complete()
  end
end, { desc = "Show all completions at cursor" })

-- Trigger function signature / argument list with Ctrl-k in insert mode
map("i", "<C-k>", function()
  local ok, lsp_sig = pcall(require, "lsp_signature")
  if ok and lsp_sig.toggle_float_win then
    lsp_sig.toggle_float_win()
  else
    vim.lsp.buf.signature_help()
  end
end, { desc = "Trigger argument list / signature help" })


-- Format and force save (:w!)
local function format_and_save()
  local ok, conform = pcall(require, "conform")
  if ok then
    pcall(conform.format, { async = false, lsp_fallback = true })
  else
    pcall(vim.lsp.buf.format, { async = false })
  end

  local ok_save, err = pcall(vim.cmd, "w!")
  if not ok_save then
    vim.notify("Save failed: " .. tostring(err), vim.log.levels.ERROR)
  end
end

-- Quick save & quit
map("n", "<leader>w", "<cmd>w<CR>", { desc = "Save file" })
map("n", "<leader>q", "<cmd>q<CR>", { desc = "Quit" })

-- Save & format mappings
map("n", "aa", format_and_save, { desc = "Format & force save (:w!)" })
map("n", "aaa", format_and_save, { desc = "Format & force save (:w!)" })
map("n", "aaaa", format_and_save, { desc = "Format & force save (:w!)" })
map("i", "aaaa", function()
  vim.cmd("stopinsert")
  format_and_save()
end, { desc = "Format & force save (:w!) from insert mode" })


-- Window navigation
map("n", "<C-h>", "<C-w>h", { desc = "Go to Left Window" })
map("n", "<C-j>", "<C-w>j", { desc = "Go to Lower Window" })
map("n", "<C-k>", "<C-w>k", { desc = "Go to Upper Window" })
map("n", "<C-l>", "<C-w>l", { desc = "Go to Right Window" })

-- Terminal window navigation (exit terminal mode and jump window directly)
map("t", "<C-h>", "<C-\\><C-n><C-w>h", { desc = "Jump to Left Window from Terminal" })
map("t", "<C-l>", "<C-\\><C-n><C-w>l", { desc = "Jump to Right Window from Terminal" })
map("t", "<C-j>", "<C-\\><C-n><C-w>j", { desc = "Jump to Lower Window from Terminal" })
map("t", "<C-k>", "<C-\\><C-n><C-w>k", { desc = "Jump to Upper Window from Terminal" })
map("t", "jk", "<C-\\><C-n>", { desc = "Exit Terminal mode" })

-- Buffer navigation (switch open file tabs)
map("n", "<Tab>", "<cmd>bnext<cr>", { desc = "Next Buffer" })
map("n", "<S-Tab>", "<cmd>bprevious<cr>", { desc = "Prev Buffer" })
map("n", "<A-Tab>", "<cmd>bnext<cr>", { desc = "Next Buffer" })
map("n", "<S-h>", "<cmd>bprevious<cr>", { desc = "Prev Buffer" })
map("n", "<S-l>", "<cmd>bnext<cr>", { desc = "Next Buffer" })
map("n", "<leader>bd", "<cmd>bdelete<cr>", { desc = "Delete Buffer" })

-- Move lines in visual mode
map("v", "J", ":m '>+1<CR>gv=gv", { desc = "Move line down" })
map("v", "K", ":m '<-2<CR>gv=gv", { desc = "Move line up" })

-- Stay in indent mode
map("v", "<", "<gv")
map("v", ">", ">gv")

-- Toggle diagnostics (errors/warnings) on/off
local diagnostics_enabled = true
map("n", "<leader>td", function()
  diagnostics_enabled = not diagnostics_enabled
  if diagnostics_enabled then
    vim.diagnostic.config({ virtual_text = true, signs = true, underline = true })
    vim.notify("Diagnostics ON 👀", vim.log.levels.INFO)
  else
    vim.diagnostic.config({ virtual_text = false, signs = false, underline = false })
    vim.notify("Diagnostics OFF 🙈", vim.log.levels.WARN)
  end
end, { desc = "Toggle diagnostics on/off" })

-- Diagnostics quickfix
map("n", "[d", vim.diagnostic.goto_prev, { desc = "Previous Diagnostic" })
map("n", "]d", vim.diagnostic.goto_next, { desc = "Next Diagnostic" })
map("n", "<leader>d", vim.diagnostic.open_float, { desc = "Show Line Diagnostics" })
map("n", "ee", function()
  vim.diagnostic.open_float({ scope = "line", border = "rounded" })
end, { desc = "Show Line Diagnostics Error" })
