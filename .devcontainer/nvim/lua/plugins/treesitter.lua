return {
  {
    "nvim-treesitter/nvim-treesitter",
    branch = "master",
    build = ":TSUpdate",
    event = { "BufReadPost", "BufNewFile" },
    config = function()
      require("nvim-treesitter.configs").setup({
        ensure_installed = {
          "python",
          "go",
          "gomod",
          "gowork",
          "gosum",
          "lua",
          "bash",
          "json",
          "yaml",
          "markdown",
          "markdown_inline",
        },
        parser_install_dir = vim.fn.stdpath("data") .. "/site",
        sync_install = false,
        auto_install = false,
        highlight = {
          enable = true,
          disable = function(lang, buf)
            local max_filesize = 100 * 1024 -- 100 KB
            local ok, stats = pcall(vim.uv.fs_stat, vim.api.nvim_buf_get_name(buf))
            if ok and stats and stats.size > max_filesize then
              return true
            end
          end,
          additional_vim_regex_highlighting = false,
        },
        indent = {
          enable = true,
        },
      })

      -- Neovim 0.12 compat: nvim-treesitter (master) assumes match[id] is a single TSNode.
      local query = require("vim.treesitter.query")
      local ts_opts = { force = true, all = false }
      local html_script_types = {
        importmap = "json",
        module = "javascript",
        ["application/ecmascript"] = "javascript",
        ["text/ecmascript"] = "javascript",
      }
      local info_aliases = {
        ex = "elixir",
        pl = "perl",
        sh = "bash",
        uxn = "uxntal",
        ts = "typescript",
      }
      local function safe_node_text(match, id, bufnr, q_opts)
        local node = match[id]
        if type(node) == "table" and not getmetatable(node) then
          node = node[#node]
        end
        if not node or (type(node) ~= "userdata" and type(node.range) ~= "function") then
          return nil
        end
        local ok, text = pcall(vim.treesitter.get_node_text, node, bufnr, q_opts)
        return ok and text or nil
      end

      query.add_directive("set-lang-from-mimetype!", function(match, _, bufnr, pred, metadata)
        local text = safe_node_text(match, pred[2], bufnr)
        if not text then
          return
        end
        local configured = html_script_types[text]
        local parts = vim.split(text, "/", {})
        metadata["injection.language"] = configured or parts[#parts]
      end, ts_opts)

      query.add_directive("set-lang-from-info-string!", function(match, _, bufnr, pred, metadata)
        local text = safe_node_text(match, pred[2], bufnr)
        if not text then
          return
        end
        local alias = text:lower()
        metadata["injection.language"] = vim.filetype.match({ filename = "a." .. alias })
          or info_aliases[alias]
          or alias
      end, ts_opts)

      query.add_directive("downcase!", function(match, _, bufnr, pred, metadata)
        local id = pred[2]
        local text = safe_node_text(match, id, bufnr, { metadata = metadata[id] })
        if not text then
          return
        end
        metadata[id] = metadata[id] or {}
        metadata[id].text = text:lower()
      end, ts_opts)
    end,
  },
}
