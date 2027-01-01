#!/usr/bin/env bash
# 第一次建好 codespace、以及每次 Rebuild Container 時跑一次（postCreateCommand）。學員不用自己打這些。
# 做的事：~/agent 指到這個 repo、裝 tmux 與沙箱與排程、照官方指令裝兩個程式代理人並連進 /usr/local/bin
# （tmux 的登入 shell、cron 都找得到）。金鑰不經過這裡：學員照第 1 章自己寫進 ~/.config/caa/key（權限 600）。
# 哪一步失敗就停下來、不印「設定完成。」，學員照第 1 章「開 codespace」那頁 Rebuild。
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
# 萬一帳號裡有同名的 secret，也不讓金鑰出現在終端機的環境變數裡（金鑰只放金鑰檔）
grep -qx 'unset LLM_API_KEY' "$HOME/.bashrc" || echo 'unset LLM_API_KEY' >> "$HOME/.bashrc"
for c in claude opencode tmux bwrap crontab python3; do
  command -v "$c" >/dev/null || { echo "少了 $c，設定沒有完成。"; exit 1; }
done
echo "設定完成。"
