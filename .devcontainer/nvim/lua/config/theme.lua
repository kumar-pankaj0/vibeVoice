local M = {}

local mode_file = vim.fn.expand("~/.termux/theme_mode")

function M.get_mode()
  local f = io.open(mode_file, "r")
  if f then
    local content = f:read("*all")
    f:close()
    if content then
      content = content:gsub("%s+", "")
      if content == "vscode" or content == "atom-monokai-dark" or content == "monokai" or content == "blue" or content == "darkblue" or content == "dark" or content == "light" then
        return content
      end
    end
  end
  return "vscode"
end

function M.set_mode(mode)
  local f = io.open(mode_file, "w")
  if f then
    f:write(mode .. "\n")
    f:close()
  end
  M.apply(mode)
end

-- ==============================================================================
-- Atom Monokai Dark Theme (https://github.com/james2doyle/atom-monokai-dark)
-- ==============================================================================
function M.apply_atom_monokai_dark()
  vim.o.background = "dark"
  pcall(vim.cmd.colorscheme, "atom-monokai-dark")
end

-- ==============================================================================
-- Classic Vim Blue Theme (Steven Vertigan palette from Vim 6/7/8/9)
-- ==============================================================================
function M.apply_blue()
  vim.o.background = "dark"
  pcall(vim.cmd.colorscheme, "blue")

  local blue_bg     = "#000087"
  local blue_cursor = "#005faf"
  local blue_float  = "#00006f"
  local gold        = "#ffd700"
  local cyan        = "#5fffff"
  local teal        = "#008787"
  local white       = "#ffffff"
  local green       = "#00ff00"

  vim.api.nvim_set_hl(0, "Normal", { bg = blue_bg, fg = gold })
  vim.api.nvim_set_hl(0, "NormalNC", { bg = blue_bg, fg = gold })
  vim.api.nvim_set_hl(0, "SignColumn", { bg = blue_bg })
  vim.api.nvim_set_hl(0, "LineNr", { bg = blue_bg, fg = cyan })
  vim.api.nvim_set_hl(0, "CursorLineNr", { bg = blue_cursor, fg = gold, bold = true })
  vim.api.nvim_set_hl(0, "CursorLine", { bg = blue_cursor })
  vim.api.nvim_set_hl(0, "EndOfBuffer", { bg = blue_bg, fg = blue_bg })
  vim.api.nvim_set_hl(0, "WinSeparator", { fg = teal, bg = blue_bg })
  vim.api.nvim_set_hl(0, "VertSplit", { fg = teal, bg = blue_bg })

  vim.api.nvim_set_hl(0, "NormalFloat", { bg = blue_float, fg = gold })
  vim.api.nvim_set_hl(0, "FloatBorder", { bg = blue_float, fg = cyan })

  vim.api.nvim_set_hl(0, "NvimTreeNormal", { bg = "#000077", fg = gold })
  vim.api.nvim_set_hl(0, "NvimTreeNormalNC", { bg = "#000077", fg = gold })
  vim.api.nvim_set_hl(0, "NvimTreeEndOfBuffer", { bg = "#000077", fg = "#000077" })
  vim.api.nvim_set_hl(0, "NvimTreeWinSeparator", { fg = teal, bg = blue_bg })
  vim.api.nvim_set_hl(0, "NvimTreeCursorLine", { bg = blue_cursor })

  vim.api.nvim_set_hl(0, "TelescopeNormal", { bg = blue_float, fg = gold })
  vim.api.nvim_set_hl(0, "TelescopeBorder", { bg = blue_float, fg = cyan })
  vim.api.nvim_set_hl(0, "TelescopePromptNormal", { bg = blue_bg, fg = white })
  vim.api.nvim_set_hl(0, "TelescopePromptBorder", { bg = blue_bg, fg = cyan })
  vim.api.nvim_set_hl(0, "TelescopeSelection", { bg = blue_cursor, fg = gold, bold = true })

  vim.api.nvim_set_hl(0, "nCursor", { fg = "#000000", bg = green })
  vim.api.nvim_set_hl(0, "iCursor", { fg = "#000000", bg = gold })
end

-- ==============================================================================
-- Vim DarkBlue Variant (#000040 deeper midnight navy palette)
-- ==============================================================================
function M.apply_darkblue()
  vim.o.background = "dark"
  pcall(vim.cmd.colorscheme, "darkblue")

  local dark_bg     = "#000040"
  local dark_float  = "#00002b"
  local fg_silver   = "#c0c0c0"
  local cyan        = "#80a0ff"

  vim.api.nvim_set_hl(0, "Normal", { bg = dark_bg, fg = fg_silver })
  vim.api.nvim_set_hl(0, "NormalNC", { bg = dark_bg, fg = fg_silver })
  vim.api.nvim_set_hl(0, "SignColumn", { bg = dark_bg })
  vim.api.nvim_set_hl(0, "EndOfBuffer", { bg = dark_bg, fg = dark_bg })
  vim.api.nvim_set_hl(0, "NormalFloat", { bg = dark_float, fg = fg_silver })
  vim.api.nvim_set_hl(0, "FloatBorder", { bg = dark_float, fg = cyan })
  vim.api.nvim_set_hl(0, "NvimTreeNormal", { bg = dark_float, fg = fg_silver })
  vim.api.nvim_set_hl(0, "NvimTreeNormalNC", { bg = dark_float, fg = fg_silver })
  vim.api.nvim_set_hl(0, "NvimTreeEndOfBuffer", { bg = dark_float, fg = dark_float })
  vim.api.nvim_set_hl(0, "nCursor", { fg = "#000000", bg = "#00ff00" })
  vim.api.nvim_set_hl(0, "iCursor", { fg = "#000000", bg = "#ffffff" })
end

-- ==============================================================================
-- Ubuntu Aubergine / Lackluster Theme
-- ==============================================================================
function M.apply_dark()
  vim.o.background = "dark"
  local lackluster = require("lackluster")
  local aubergine = "#300a24"
  local aubergine_cursorline = "#3f0e30"
  local aubergine_float = "#3a0c2c"

  lackluster.setup({
    tweak_background = {
      normal = aubergine,
      telescope = aubergine,
      menu = "default",
      popup = "default",
    },
  })

  pcall(vim.cmd.colorscheme, "lackluster-hack")

  local white  = "#ffffff"
  local blue   = "#729fcf"
  local green  = "#8ae234"
  local cyan   = "#34e2e2"
  local yellow = "#fce94f"
  local purple = "#ad7fa8"

  vim.api.nvim_set_hl(0, "Normal", { bg = aubergine, fg = white })
  vim.api.nvim_set_hl(0, "NormalNC", { bg = aubergine, fg = white })
  vim.api.nvim_set_hl(0, "SignColumn", { bg = aubergine })
  vim.api.nvim_set_hl(0, "LineNr", { bg = aubergine, fg = "#75507b" })
  vim.api.nvim_set_hl(0, "CursorLineNr", { bg = aubergine_cursorline, fg = white })
  vim.api.nvim_set_hl(0, "CursorLine", { bg = aubergine_cursorline })
  vim.api.nvim_set_hl(0, "EndOfBuffer", { bg = aubergine, fg = aubergine })
  vim.api.nvim_set_hl(0, "NormalFloat", { bg = aubergine_float, fg = white })
  vim.api.nvim_set_hl(0, "FloatBorder", { bg = aubergine_float, fg = "#75507b" })
  vim.api.nvim_set_hl(0, "NvimTreeNormal", { bg = aubergine, fg = white })
  vim.api.nvim_set_hl(0, "NvimTreeNormalNC", { bg = aubergine, fg = white })
  vim.api.nvim_set_hl(0, "NvimTreeEndOfBuffer", { bg = aubergine, fg = aubergine })

  vim.api.nvim_set_hl(0, "Function", { fg = white })
  vim.api.nvim_set_hl(0, "@function", { fg = white })
  vim.api.nvim_set_hl(0, "@function.call", { fg = white })
  vim.api.nvim_set_hl(0, "@function.method", { fg = white })
  vim.api.nvim_set_hl(0, "@function.method.call", { fg = white })
  vim.api.nvim_set_hl(0, "@variable", { fg = white })
  vim.api.nvim_set_hl(0, "Identifier", { fg = white })
  vim.api.nvim_set_hl(0, "Keyword", { fg = blue })
  vim.api.nvim_set_hl(0, "@keyword", { fg = blue })
  vim.api.nvim_set_hl(0, "String", { fg = green })
  vim.api.nvim_set_hl(0, "@string", { fg = green })
  vim.api.nvim_set_hl(0, "Type", { fg = cyan })
  vim.api.nvim_set_hl(0, "@type", { fg = cyan })
  vim.api.nvim_set_hl(0, "Comment", { fg = purple, italic = true })
  vim.api.nvim_set_hl(0, "@comment", { fg = purple, italic = true })
  vim.api.nvim_set_hl(0, "Number", { fg = yellow })
  vim.api.nvim_set_hl(0, "@number", { fg = yellow })
  vim.api.nvim_set_hl(0, "nCursor", { fg = "#000000", bg = "#FFD700" })
  vim.api.nvim_set_hl(0, "iCursor", { fg = "#000000", bg = "#FF0000" })
end

-- ==============================================================================
-- GitHub Light Theme
-- ==============================================================================
function M.apply_light()
  vim.o.background = "light"
  local ok = pcall(vim.cmd.colorscheme, "github_light")
  if not ok then
    pcall(vim.cmd.colorscheme, "quiet")
  end

  local bg_white = "#ffffff"
  local fg_dark = "#24292f"
  local bg_subtle = "#f6f8fa"
  local border_color = "#d0d7de"
  local muted_gray = "#6e7781"

  vim.api.nvim_set_hl(0, "Normal", { bg = bg_white, fg = fg_dark })
  vim.api.nvim_set_hl(0, "NormalNC", { bg = bg_white, fg = fg_dark })
  vim.api.nvim_set_hl(0, "SignColumn", { bg = bg_white })
  vim.api.nvim_set_hl(0, "LineNr", { bg = bg_white, fg = muted_gray })
  vim.api.nvim_set_hl(0, "CursorLineNr", { bg = bg_subtle, fg = fg_dark, bold = true })
  vim.api.nvim_set_hl(0, "CursorLine", { bg = bg_subtle })
  vim.api.nvim_set_hl(0, "EndOfBuffer", { bg = bg_white, fg = bg_white })
  vim.api.nvim_set_hl(0, "NormalFloat", { bg = bg_subtle, fg = fg_dark })
  vim.api.nvim_set_hl(0, "FloatBorder", { bg = bg_subtle, fg = border_color })
  vim.api.nvim_set_hl(0, "NvimTreeNormal", { bg = bg_subtle, fg = fg_dark })
  vim.api.nvim_set_hl(0, "NvimTreeNormalNC", { bg = bg_subtle, fg = fg_dark })
  vim.api.nvim_set_hl(0, "NvimTreeEndOfBuffer", { bg = bg_subtle, fg = bg_subtle })

  vim.api.nvim_set_hl(0, "nCursor", { fg = "#ffffff", bg = "#0969da" })
  vim.api.nvim_set_hl(0, "iCursor", { fg = "#ffffff", bg = "#cf222e" })
end

-- ==============================================================================
-- VS Code Default Dark+ Theme (Mofiqul/vscode.nvim)
-- ==============================================================================
function M.apply_vscode()
  vim.o.background = "dark"
  local ok_vs, vscode = pcall(require, "vscode")
  if ok_vs then
    vscode.setup({
      style = "dark",
      transparent = false,
      italic_comments = true,
    })
  end
  local ok = pcall(vim.cmd.colorscheme, "vscode")
  if not ok then
    pcall(vim.cmd.colorscheme, "github_dark_default")
  end
  vim.api.nvim_set_hl(0, "nCursor", { fg = "#000000", bg = "#FFD700" })
  vim.api.nvim_set_hl(0, "iCursor", { fg = "#000000", bg = "#FF0000" })
end

-- ==============================================================================
-- Theme Router
-- ==============================================================================
function M.apply(mode)
  mode = mode or M.get_mode()
  if mode == "vscode" then
    M.apply_vscode()
  elseif mode == "atom-monokai-dark" or mode == "monokai" then
    M.apply_atom_monokai_dark()
  elseif mode == "blue" then
    M.apply_blue()
  elseif mode == "darkblue" then
    M.apply_darkblue()
  elseif mode == "light" then
    M.apply_light()
  else
    M.apply_dark()
  end
end

function M.toggle()
  local current = M.get_mode()
  local new_mode = (current == "light") and "atom-monokai-dark" or "light"
  M.set_mode(new_mode)
  vim.notify("Switched theme to: " .. new_mode, vim.log.levels.INFO)
end

return M
