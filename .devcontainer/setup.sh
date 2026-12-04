#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$HOME/.local/bin" "$HOME/.config"
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"

# 1. Install CLI search dependencies for Telescope / Treesitter
missing_apt=()
command -v rg >/dev/null 2>&1 || missing_apt+=(ripgrep)
command -v fdfind >/dev/null 2>&1 || command -v fd >/dev/null 2>&1 || missing_apt+=(fd-find)
if [[ ${#missing_apt[@]} -gt 0 ]] && command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq "${missing_apt[@]}"
fi
if command -v fdfind >/dev/null 2>&1 && ! command -v fd >/dev/null 2>&1; then
  ln -sf "$(command -v fdfind)" "$HOME/.local/bin/fd"
fi

# 2. Install latest Neovim (v0.12+) so vim.lsp.config / plugins work cleanly
ARCH="$(uname -m)"
if [[ "$ARCH" == "x86_64" ]]; then
  NVIM_TAR="nvim-linux-x86_64.tar.gz"
  NVIM_DIR="nvim-linux-x86_64"
elif [[ "$ARCH" == "aarch64" ]]; then
  NVIM_TAR="nvim-linux-arm64.tar.gz"
  NVIM_DIR="nvim-linux-arm64"
else
  NVIM_TAR=""
fi

if [[ -n "$NVIM_TAR" ]] && { ! command -v nvim >/dev/null 2>&1 || [[ ! -x /usr/local/nvim/bin/nvim ]]; }; then
  tmp_tar="$(mktemp /tmp/nvim.XXXXXX.tar.gz)"
  curl -fsSL "https://github.com/neovim/neovim/releases/latest/download/$NVIM_TAR" -o "$tmp_tar"
  sudo rm -rf /usr/local/nvim
  sudo mkdir -p /usr/local/nvim
  sudo tar -C /usr/local/nvim --strip-components=1 -xzf "$tmp_tar"
  sudo ln -sf /usr/local/nvim/bin/nvim /usr/local/bin/nvim
  rm -f "$tmp_tar"
fi

# 3. Install Python LSP (ty) + linter/formatter (ruff) for completions & hover docs
if command -v uv >/dev/null 2>&1; then
  command -v ty >/dev/null 2>&1 || UV_HTTP_TIMEOUT=60 uv tool install ty || python3 -m pip install --user -q ty || true
  command -v ruff >/dev/null 2>&1 || UV_HTTP_TIMEOUT=60 uv tool install ruff || python3 -m pip install --user -q ruff || true
fi

# 4. Sync Neovim config from repo into ~/.config/nvim
if [[ -d "$HOME/.config/nvim" && ! -L "$HOME/.config/nvim" ]]; then
  rm -rf "$HOME/.config/nvim.bak"
  mv "$HOME/.config/nvim" "$HOME/.config/nvim.bak"
fi
rm -rf "$HOME/.config/nvim"
cp -a "$SCRIPT_DIR/nvim" "$HOME/.config/nvim"

# Bootstrap Lazy plugins headlessly
if command -v nvim >/dev/null 2>&1; then
  nvim --headless "+Lazy! sync" +qa || true
fi

# 5. Enable terminal Vi mode with jk/kj/jj escape chords in ~/.inputrc
touch "$HOME/.inputrc"
if ! grep -q ">>> codespace-vi-mode >>>" "$HOME/.inputrc"; then
  cat >> "$HOME/.inputrc" << 'EOF'

# >>> codespace-vi-mode >>>
set editing-mode vi
set keyseq-timeout 300
$if mode=vi
set keymap vi-insert
"jk": vi-movement-mode
"kj": vi-movement-mode
"jj": vi-movement-mode
$endif
# <<< codespace-vi-mode <<<
EOF
fi

# 6. Enable Vi mode + nvim defaults in ~/.bashrc
touch "$HOME/.bashrc"
if ! grep -q ">>> codespace-nvim-env >>>" "$HOME/.bashrc"; then
  cat >> "$HOME/.bashrc" << 'EOF'

# >>> codespace-nvim-env >>>
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"
export EDITOR="nvim"
export VISUAL="nvim"
set -o vi
# <<< codespace-nvim-env <<<
EOF
fi

echo "Codespace Neovim + terminal Vi mode setup complete!"
