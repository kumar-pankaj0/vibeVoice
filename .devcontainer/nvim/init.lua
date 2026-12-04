-- Leader keys
vim.g.mapleader = " "
vim.g.maplocalleader = " "

-- Load core settings
require("config.options")
require("config.keymaps")

-- Bootstrap & load lazy.nvim
require("config.lazy")
