return {
  {
    "Mofiqul/vscode.nvim",
    lazy = false,
    priority = 1000,
  },
  {
    "slugbyte/lackluster.nvim",
    lazy = true,
  },
  {
    "projekt0n/github-nvim-theme",
    name = "github-theme",
    lazy = false,
    priority = 1000,
    config = function()
      require("github-theme").setup({
        options = {
          transparent = false,
        },
      })

      local theme = require("config.theme")
      theme.apply()

      -- User commands for seamless theme switching
      vim.api.nvim_create_user_command("ThemeMonokaiDark", function()
        theme.set_mode("atom-monokai-dark")
      end, { desc = "Switch to Atom Monokai Dark theme" })

      vim.api.nvim_create_user_command("ThemeMonokai", function()
        theme.set_mode("atom-monokai-dark")
      end, { desc = "Switch to Atom Monokai Dark theme" })

      vim.api.nvim_create_user_command("ThemeVSCode", function()
        theme.set_mode("vscode")
      end, { desc = "Switch to VS Code Default Dark+ theme" })

      vim.api.nvim_create_user_command("ThemeBlue", function()
        theme.set_mode("blue")
      end, { desc = "Switch to classic Vim Blue theme" })

      vim.api.nvim_create_user_command("ThemeDarkBlue", function()
        theme.set_mode("darkblue")
      end, { desc = "Switch to Vim DarkBlue theme" })

      vim.api.nvim_create_user_command("ThemeDark", function()
        theme.set_mode("dark")
      end, { desc = "Switch to Ubuntu Aubergine theme" })

      vim.api.nvim_create_user_command("ThemeLight", function()
        theme.set_mode("light")
      end, { desc = "Switch to light theme" })

      vim.api.nvim_create_user_command("ThemeToggle", function()
        theme.toggle()
      end, { desc = "Toggle theme between light and Atom Monokai Dark" })
    end,
  },
}
