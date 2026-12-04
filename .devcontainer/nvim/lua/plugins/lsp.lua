return {
  {
    "neovim/nvim-lspconfig",
    dependencies = {
      "hrsh7th/cmp-nvim-lsp",
    },
    event = { "BufReadPre", "BufNewFile" },
    config = function()
      local cmp_nvim_lsp = require("cmp_nvim_lsp")
      local capabilities = cmp_nvim_lsp.default_capabilities()

      -- Keymaps on LSP attach
      vim.api.nvim_create_autocmd("LspAttach", {
        group = vim.api.nvim_create_augroup("UserLspConfig", { clear = true }),
        callback = function(ev)
          local bufnr = ev.buf
          local nmap = function(keys, func, desc)
            vim.keymap.set("n", keys, func, { buffer = bufnr, desc = "LSP: " .. desc })
          end

          nmap("gd", vim.lsp.buf.definition, "Go to Definition")
          nmap("gD", vim.lsp.buf.declaration, "Go to Declaration")
          nmap("gr", vim.lsp.buf.references, "Go to References")
          nmap("gi", vim.lsp.buf.implementation, "Go to Implementation")
          nmap("K", vim.lsp.buf.hover, "Hover Documentation")
          nmap("gh", vim.lsp.buf.hover, "Hover Documentation")
          nmap("gp", vim.lsp.buf.signature_help, "Parameter Signature Help")
          nmap("<C-k>", vim.lsp.buf.signature_help, "Signature Help")
          vim.keymap.set("i", "<C-p>", vim.lsp.buf.signature_help, { buffer = bufnr, desc = "Signature Help" })
          vim.keymap.set("i", "<C-k>", vim.lsp.buf.signature_help, { buffer = bufnr, desc = "Signature Help" })
          nmap("<leader>cr", vim.lsp.buf.rename, "Rename Symbol")
          nmap("<leader>ca", vim.lsp.buf.code_action, "Code Action")
          nmap("<leader>cf", function()
            vim.lsp.buf.format({ async = true })
          end, "Format Document")
        end,
      })

      -- Native Rust Python Language Server (ty) — ~40 MB RAM vs Pyright's 1.5 GB Node.js
      if vim.fn.executable("ty") == 1 then
        vim.lsp.config("ty", {
          cmd = { "ty", "server" },
          filetypes = { "python" },
          root_markers = { "pyproject.toml", ".git" },
          capabilities = capabilities,
          handlers = {
            ["textDocument/publishDiagnostics"] = function() end,
          },
          settings = {
            ty = {
              inlayHints = {
                variableTypes = false,
                callArgumentNames = false,
              },
              completions = {
                autoImport = false,
              },
            },
          },
          on_attach = function(client, _)
            -- Stop LSP semantic tokens from forcing continuous terminal repaints
            client.server_capabilities.semanticTokensProvider = nil
            client.server_capabilities.diagnosticProvider = nil
          end,
        })
        vim.lsp.enable("ty")
      elseif vim.fn.executable("pyright") == 1 then
        local venv_py = vim.fn.getcwd() .. "/.venv/bin/python"
        local py_path = vim.fn.executable(venv_py) == 1 and venv_py or nil
        vim.lsp.config("pyright", {
          capabilities = capabilities,
          settings = {
            python = {
              pythonPath = py_path,
              analysis = {
                autoSearchPaths = true,
                useLibraryCodeForTypes = false,
                diagnosticMode = "openFilesOnly",
                typeCheckingMode = "off",
              },
            },
          },
        })
        vim.lsp.enable("pyright")
      else
        local wrapper = vim.fn.expand("~/.local/bin/pylsp-wrapper")
        local venv_pylsp = vim.fn.getcwd() .. "/.venv/bin/pylsp"
        local pylsp_bin = "pylsp"
        if vim.fn.executable(wrapper) == 1 then
          pylsp_bin = wrapper
        elseif vim.fn.executable(venv_pylsp) == 1 then
          pylsp_bin = venv_pylsp
        end

        if vim.fn.executable(pylsp_bin) == 1 then
          vim.lsp.config("pylsp", {
            cmd = { pylsp_bin },
            capabilities = capabilities,
            settings = {
              pylsp = {
                plugins = {
                  pycodestyle = { enabled = false },
                  mccabe = { enabled = false },
                  flake8 = { enabled = false },
                  jedi_completion = {
                    enabled = true,
                    include_params = true,
                    fuzzy = true,
                  },
                  jedi_hover = { enabled = true },
                  jedi_definition = { enabled = true },
                },
              },
            },
          })
          vim.lsp.enable("pylsp")
        end
      end

      if vim.fn.executable("ruff") == 1 then
        vim.lsp.config("ruff", {
          capabilities = capabilities,
          on_attach = function(client, _)
            client.server_capabilities.hoverProvider = false
          end,
        })
        vim.lsp.enable("ruff")
      end

      -- Go (gopls)
      if vim.fn.executable("gopls") == 1 then
        vim.lsp.config("gopls", {
          capabilities = capabilities,
          settings = {
            gopls = {
              analyses = {
                unusedparams = true,
                shadow = true,
              },
              staticcheck = true,
              completeUnimported = true,
              usePlaceholders = true,
            },
          },
        })
        vim.lsp.enable("gopls")
      end

      -- Diagnostic icons & layout
      local signs = { Error = " ", Warn = " ", Hint = " ", Info = " " }
      for type, icon in pairs(signs) do
        local hl = "DiagnosticSign" .. type
        vim.fn.sign_define(hl, { text = icon, texthl = hl, numhl = "" })
      end

      vim.diagnostic.config({
        virtual_text = { prefix = "●" },
        underline = true,
        update_in_insert = false,
        severity_sort = true,
        float = {
          border = "rounded",
          source = "always",
        },
      })

      vim.lsp.handlers["textDocument/hover"] = function(err, result, ctx, config)
        config = vim.tbl_extend("force", config or {}, { border = "rounded" })
        return vim.lsp.handlers.hover(err, result, ctx, config)
      end

      vim.lsp.handlers["textDocument/signatureHelp"] = function(err, result, ctx, config)
        config = vim.tbl_extend("force", config or {}, { border = "rounded" })
        return vim.lsp.handlers.signature_help(err, result, ctx, config)
      end
    end,
  },

  -- Floating function signature help while typing arguments func(...)
  {
    "ray-x/lsp_signature.nvim",
    event = "InsertEnter",
    opts = {
      bind = true,
      doc_lines = 4,
      max_height = 8,
      max_width = 60,
      wrap = true,
      floating_window = false, -- Disabled: do not auto-open floating window while typing arguments
      floating_window_above_cur_line = true,
      close_timeout = 3000,
      fix_pos = false,
      hint_enable = false, -- Disabled: do not auto-show virtual hint text
      hint_prefix = "👉 ",
      hint_scheme = "String",
      hi_parameter = "LspSignatureActiveParameter",
      handler_opts = {
        border = "rounded",
      },
      always_trigger = false, -- Disabled: do not auto-trigger signature on every char
      toggle_key = "<C-s>",
    },
    config = function(_, opts)
      require("lsp_signature").setup(opts)
    end,
  },
}
