-- atom-monokai-dark colorscheme for Neovim
-- Cleaned palette: Straight text (no italics), more white, red keywords, blue types, yellow strings, zero green/orange.

vim.cmd("hi clear")
if vim.fn.exists("syntax_on") == 1 then
  vim.cmd("syntax reset")
end

vim.g.colors_name = "atom-monokai-dark"
vim.o.background = "dark"

local c = {
  dark        = "#0D0D0D", -- Pitch dark background
  gutter      = "#F8F8F2", -- Off-white text & gutter
  white       = "#FFFFFF", -- Crisp clean white (functions, classes, params, variables)
  cursor      = "#F8F8F0", -- Pure crisp cursor
  blue        = "#66D9EF", -- Types, storage type, builtins
  comment     = "#75715E", -- Muted olive/gray comments (straight text)
  string      = "#E6DB74", -- Soft warm yellow strings
  const       = "#AE81FF", -- Purple constants, numbers, booleans
  keyword     = "#F92672", -- Vibrant red / magenta keywords & operators

  -- Computed UI contrasts
  cursorline  = "#1E1E1E",
  selection   = "#333333",
  line_nr     = "#555555",
  split       = "#262626",
  float_bg    = "#141414",
  border      = "#333333",
  pmenu_sel   = "#2A2A2A",
  search_bg   = "#FFE792",
  search_fg   = "#0D0D0D",
}

local hl = function(group, opts)
  vim.api.nvim_set_hl(0, group, opts)
end

-- ==============================================================================
-- Editor Base Highlights
-- ==============================================================================
hl("Normal",       { fg = c.gutter, bg = c.dark })
hl("NormalNC",     { fg = c.gutter, bg = c.dark })
hl("SignColumn",   { bg = c.dark })
hl("LineNr",       { fg = c.line_nr, bg = c.dark })
hl("CursorLineNr", { fg = c.white, bg = c.cursorline, bold = true })
hl("CursorLine",   { bg = c.cursorline })
hl("CursorColumn", { bg = c.cursorline })
hl("ColorColumn",  { bg = c.cursorline })
hl("Visual",       { bg = c.selection })
hl("VisualNOS",    { bg = c.selection })
hl("EndOfBuffer",  { fg = c.dark, bg = c.dark })
hl("Cursor",       { fg = c.dark, bg = c.cursor })
hl("lCursor",      { fg = c.dark, bg = c.cursor })
hl("CursorIM",     { fg = c.dark, bg = c.cursor })
hl("VertSplit",    { fg = c.split, bg = c.dark })
hl("WinSeparator", { fg = c.split, bg = c.dark })
hl("Directory",    { fg = c.blue })
hl("Title",        { fg = c.white, bold = true })
hl("NonText",      { fg = "#3B3A32" })
hl("SpecialKey",   { fg = "#3B3A32" })
hl("Conceal",      { fg = c.comment })

-- ==============================================================================
-- Search & Matching
-- ==============================================================================
hl("Search",       { fg = c.search_fg, bg = c.search_bg })
hl("IncSearch",    { fg = c.white, bg = c.keyword, bold = true })
hl("CurSearch",    { fg = c.white, bg = c.keyword, bold = true })
hl("MatchParen",   { fg = c.keyword, bg = c.selection, bold = true })

-- ==============================================================================
-- Popup Menus & Floating Windows
-- ==============================================================================
hl("Pmenu",        { fg = c.gutter, bg = c.float_bg })
hl("PmenuSel",     { fg = c.white, bg = c.pmenu_sel, bold = true })
hl("PmenuSbar",    { bg = c.float_bg })
hl("PmenuThumb",   { bg = c.selection })
hl("NormalFloat",  { fg = c.gutter, bg = c.float_bg })
hl("FloatBorder",  { fg = c.border, bg = c.float_bg })
hl("FloatTitle",   { fg = c.blue, bg = c.float_bg, bold = true })

-- ==============================================================================
-- StatusLine & Tabs
-- ==============================================================================
hl("StatusLine",   { fg = c.gutter, bg = c.cursorline })
hl("StatusLineNC", { fg = c.line_nr, bg = c.dark })
hl("TabLine",      { fg = c.line_nr, bg = c.dark })
hl("TabLineSel",   { fg = c.white, bg = c.cursorline, bold = true })
hl("TabLineFill",  { bg = c.dark })

-- ==============================================================================
-- Standard Syntax (Vim) - Clean straight text, more white, no green/orange
-- ==============================================================================
hl("Comment",      { fg = c.comment }) -- Straight text (no italics)
hl("String",       { fg = c.string })  -- Yellow
hl("Character",    { fg = c.string })  -- Yellow
hl("Number",       { fg = c.const })   -- Purple
hl("Float",        { fg = c.const })   -- Purple
hl("Boolean",      { fg = c.const })   -- Purple
hl("Constant",     { fg = c.const })   -- Purple
hl("Identifier",   { fg = c.white })   -- White
hl("Function",     { fg = c.white })   -- White (was green)
hl("Statement",    { fg = c.keyword }) -- Red / Pink
hl("Conditional",  { fg = c.keyword }) -- Red / Pink
hl("Repeat",       { fg = c.keyword }) -- Red / Pink
hl("Label",        { fg = c.keyword }) -- Red / Pink
hl("Operator",     { fg = c.keyword }) -- Red / Pink
hl("Keyword",      { fg = c.keyword }) -- Red / Pink
hl("Exception",    { fg = c.keyword }) -- Red / Pink
hl("PreProc",      { fg = c.keyword }) -- Red / Pink
hl("Include",      { fg = c.keyword }) -- Red / Pink
hl("Define",       { fg = c.keyword }) -- Red / Pink
hl("Macro",        { fg = c.keyword }) -- Red / Pink
hl("PreCondit",    { fg = c.keyword }) -- Red / Pink
hl("Type",         { fg = c.blue })    -- Blue (straight text, no italics)
hl("StorageClass", { fg = c.blue })    -- Blue (straight text, no italics)
hl("Structure",    { fg = c.blue })    -- Blue
hl("Typedef",      { fg = c.blue })    -- Blue
hl("Special",      { fg = c.const })
hl("SpecialChar",  { fg = c.const })
hl("Tag",          { fg = c.keyword })
hl("Delimiter",    { fg = c.white })   -- White
hl("Underlined",   { underline = true })
hl("Error",        { fg = c.cursor, bg = c.keyword })
hl("ErrorMsg",     { fg = c.keyword, bg = c.dark })
hl("WarningMsg",   { fg = c.string, bg = c.dark }) -- Yellow
hl("Todo",         { fg = c.white, bold = true })  -- White (was green)

-- ==============================================================================
-- Treesitter Syntax (Modern Neovim) - Straight text, more white, no green/orange
-- ==============================================================================
-- Comments (straight text, no italics)
hl("@comment",               { fg = c.comment })
hl("@comment.documentation", { fg = c.comment })

-- Keywords (Red / Magenta)
hl("@keyword",               { fg = c.keyword })
hl("@keyword.function",      { fg = c.keyword })
hl("@keyword.return",        { fg = c.keyword })
hl("@keyword.operator",      { fg = c.keyword })
hl("@keyword.import",        { fg = c.keyword })
hl("@keyword.conditional",   { fg = c.keyword })
hl("@keyword.repeat",        { fg = c.keyword })
hl("@keyword.coroutine",     { fg = c.keyword })
hl("@keyword.exception",     { fg = c.keyword })

-- Types & Storage (Blue, straight text, no italics)
hl("@type",                  { fg = c.blue })
hl("@type.builtin",          { fg = c.blue })
hl("@type.definition",       { fg = c.white, underline = true }) -- White (was green)
hl("@type.qualifier",        { fg = c.keyword })
hl("@storageclass",          { fg = c.keyword })

-- Functions & Methods (White, was green)
hl("@function",              { fg = c.white })
hl("@function.call",         { fg = c.white })
hl("@function.method",       { fg = c.white })
hl("@function.method.call",  { fg = c.white })
hl("@function.builtin",      { fg = c.blue })
hl("@constructor",           { fg = c.white })

-- Variables & Parameters (White, was orange, straight text)
hl("@variable",              { fg = c.white })
hl("@variable.builtin",      { fg = c.blue })   -- self, this (straight text)
hl("@variable.parameter",    { fg = c.white })  -- White (was orange, straight text)
hl("@variable.member",       { fg = c.white })
hl("@property",              { fg = c.white })
hl("@attribute",             { fg = c.white })  -- White (was green)

-- Constants & Literals
hl("@constant",              { fg = c.const })
hl("@constant.builtin",      { fg = c.const })
hl("@constant.macro",        { fg = c.const })
hl("@string",                { fg = c.string }) -- Yellow
hl("@string.regex",          { fg = c.string }) -- Yellow
hl("@string.escape",         { fg = c.const })
hl("@number",                { fg = c.const })
hl("@number.float",          { fg = c.const })
hl("@boolean",               { fg = c.const })

-- Operators & Delimiters
hl("@operator",              { fg = c.keyword })
hl("@punctuation.delimiter", { fg = c.white })
hl("@punctuation.bracket",   { fg = c.white })
hl("@punctuation.special",   { fg = c.keyword })
hl("@tag",                   { fg = c.keyword })
hl("@tag.attribute",         { fg = c.white })
hl("@tag.delimiter",         { fg = c.white })

-- ==============================================================================
-- LSP Diagnostics
-- ==============================================================================
hl("DiagnosticError",        { fg = c.keyword })
hl("DiagnosticWarn",         { fg = c.string }) -- Yellow
hl("DiagnosticInfo",         { fg = c.blue })
hl("DiagnosticHint",         { fg = c.white })  -- White
hl("DiagnosticUnderlineError", { undercurl = true, sp = c.keyword })
hl("DiagnosticUnderlineWarn",  { undercurl = true, sp = c.string })
hl("DiagnosticUnderlineInfo",  { undercurl = true, sp = c.blue })
hl("DiagnosticUnderlineHint",  { undercurl = true, sp = c.white })

-- ==============================================================================
-- NvimTree Integration
-- ==============================================================================
hl("NvimTreeNormal",         { fg = c.gutter, bg = c.float_bg })
hl("NvimTreeNormalNC",       { fg = c.gutter, bg = c.float_bg })
hl("NvimTreeEndOfBuffer",     { fg = c.float_bg, bg = c.float_bg })
hl("NvimTreeRootFolder",     { fg = c.blue, bold = true })
hl("NvimTreeFolderIcon",     { fg = c.blue })
hl("NvimTreeFolderName",     { fg = c.blue })
hl("NvimTreeOpenedFolderName", { fg = c.blue, bold = true })
hl("NvimTreeEmptyFolderName",  { fg = c.comment })
hl("NvimTreeCursorLine",     { bg = c.cursorline })
hl("NvimTreeWinSeparator",   { fg = c.split, bg = c.dark })

-- ==============================================================================
-- Telescope Integration
-- ==============================================================================
hl("TelescopeNormal",        { fg = c.gutter, bg = c.float_bg })
hl("TelescopeBorder",        { fg = c.border, bg = c.float_bg })
hl("TelescopePromptNormal",  { fg = c.gutter, bg = c.cursorline })
hl("TelescopePromptBorder",  { fg = c.border, bg = c.cursorline })
hl("TelescopePromptPrefix",  { fg = c.keyword, bold = true })
hl("TelescopeSelection",     { fg = c.white, bg = c.selection, bold = true })
hl("TelescopeSelectionCaret",{ fg = c.keyword })
hl("TelescopeMatching",      { fg = c.keyword, bold = true })

-- Cursor custom highlights
hl("nCursor",                { fg = c.dark, bg = c.cursor })
hl("iCursor",                { fg = c.dark, bg = c.keyword })
