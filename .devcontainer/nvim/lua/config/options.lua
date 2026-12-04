local opt = vim.opt

-- Line numbers
opt.number = true
opt.relativenumber = true
opt.numberwidth = 2

-- Tabs & Indentation
opt.tabstop = 4
opt.shiftwidth = 4
opt.expandtab = true
opt.autoindent = true
opt.smartindent = true

-- Search
opt.ignorecase = true
opt.smartcase = true
opt.hlsearch = true
opt.incsearch = true

-- Appearance & UI
opt.termguicolors = true
opt.signcolumn = "auto"
opt.cmdheight = 0
opt.showmode = false
opt.cursorline = true
opt.wrap = true
opt.linebreak = true
opt.breakindent = true
opt.scrolloff = 8
opt.sidescrolloff = 8

-- Split behavior
opt.splitbelow = true
opt.splitright = true

-- System & Performance
opt.clipboard = "unnamedplus"
opt.mouse = "a"
opt.undofile = true
opt.swapfile = false
opt.updatetime = 250
opt.timeoutlen = 300
opt.completeopt = { "menu", "menuone", "noselect" }
opt.pumheight = 10
opt.synmaxcol = 160

-- Aggressive LuaJIT garbage collection to keep Neovim heap under 25 MB
collectgarbage("setpause", 110)
collectgarbage("setstepmul", 400)
vim.api.nvim_create_autocmd({ "CursorHold", "BufLeave", "FocusLost" }, {
  callback = function()
    collectgarbage("collect")
  end,
})

-- Dynamic cursor colors for Light and Dark modes
opt.guicursor = "n-v-c:block-nCursor,i-ci-ve:block-iCursor,r-cr-o:block-nCursor"

local function get_cursor_colors()
  local is_light = (vim.o.background == "light")
  local is_blue = (vim.g.colors_name == "blue" or vim.g.colors_name == "darkblue")
  local is_monokai = (vim.g.colors_name == "atom-monokai-dark" or vim.g.colors_name == "monokai-dark")
  if is_light then
    return {
      normal = "#0969da",
      insert = "#cf222e",
      fg = "#ffffff",
    }
  elseif is_blue then
    return {
      normal = "#00ff00", -- Authentic Vim blue bright green cursor
      insert = "#ffd700", -- Gold insert cursor
      fg = "#000000",
    }
  elseif is_monokai then
    return {
      normal = "#F8F8F0", -- Pure crisp Monokai cursor (@cursor)
      insert = "#F92672", -- Vibrant Monokai magenta/pink (@keyword)
      fg = "#0D0D0D",
    }
  else
    return {
      normal = "#FFD700",
      insert = "#FF0000",
      fg = "#000000",
    }
  end
end

local function apply_cursor_hl()
  local c = get_cursor_colors()
  vim.api.nvim_set_hl(0, "nCursor", { fg = c.fg, bg = c.normal })
  vim.api.nvim_set_hl(0, "iCursor", { fg = c.fg, bg = c.insert })
end

vim.api.nvim_create_autocmd("ColorScheme", {
  callback = apply_cursor_hl,
})
apply_cursor_hl()

-- OSC 12 terminal escape sequence for Termux cursor color switching
local function set_cursor_color(hex)
  io.stdout:write("\027]12;" .. hex .. "\007")
end

vim.api.nvim_create_autocmd({ "VimEnter", "ModeChanged" }, {
  callback = function(args)
    local c = get_cursor_colors()
    if args.event == "VimEnter" or (args.match and args.match:match(":n")) then
      set_cursor_color(c.normal)
    elseif args.match and args.match:match(":i") then
      set_cursor_color(c.insert)
    end
  end,
})

vim.api.nvim_create_autocmd("VimLeave", {
  callback = function()
    io.stdout:write("\027]112\007")
  end,
})
