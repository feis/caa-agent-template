#!/usr/bin/env bash
# 第一次建好 codespace、以及每次 Rebuild Container 時跑一次（postCreateCommand）。學員不用自己打這些。
# 做的事：~/agent 指到這個 repo、裝 tmux 與沙箱與排程、照官方指令裝兩個程式代理人並連進 /usr/local/bin
# （tmux 的登入 shell、cron 都找得到）、把建 codespace 時填的金鑰寫成金鑰檔（權限 600），OpenCode 與 bot.py 都從那裡讀。
# 哪一步失敗就停下來、不印「設定完成。」，學員照第 1 章卡關頁 Rebuild。
set -eu
cd "$(dirname "$0")/.."
ln -sfn "$PWD" "$HOME/agent"
sudo DEBIAN_FRONTEND=noninteractive apt-get update -q
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q tmux bubblewrap cron
curl -fsSL https://claude.ai/install.sh | bash
curl -fsSL https://opencode.ai/v2/install | SHELL=/bin/bash bash -s -- --no-modify-path
sudo ln -sf "$HOME/.local/bin/claude" /usr/local/bin/claude
sudo ln -sf "$HOME/.opencode/bin/opencode" /usr/local/bin/opencode
mkdir -p "$HOME/.config/caa" && chmod 700 "$HOME/.config/caa"
if [ -n "${LLM_API_KEY:-}" ]; then
  ( umask 077; printf '%s\n' "$LLM_API_KEY" > "$HOME/.config/caa/key" )
  # codespace 把 secret 匯出到每個終端機；金鑰只留在金鑰檔，跟本機版一樣（第 13 章換金鑰只改這個檔就生效）
  grep -qx 'unset LLM_API_KEY' "$HOME/.bashrc" || echo 'unset LLM_API_KEY' >> "$HOME/.bashrc"
else
  echo "沒有填 LLM_API_KEY：金鑰檔沒建，照第 1 章卡關頁補好再 Rebuild Container。"
fi
for c in claude opencode tmux bwrap crontab python3; do
  command -v "$c" >/dev/null || { echo "少了 $c，設定沒有完成。"; exit 1; }
done
echo "設定完成。"
