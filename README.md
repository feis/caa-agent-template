# 駕馭程式代理人進階：學員範本

這是課程「駕馭程式代理人進階：擁有專屬的 AI 代理」的學員檔案。整個資料夾就是你的工作資料夾 `~/agent`。

## 上課怎麼用

上課不用在自己電腦裝任何軟體，全部在 GitHub Codespaces 裡做（瀏覽器打開就是一台裝好的 Linux）：

1. 登入 GitHub，打開 github.com/settings/codespaces，把 Default idle timeout 改成 240，按 Save。
2. 回到這個 repo，按綠色的 Code → Codespaces → 旁邊三個點 → New with options。
3. 選項頁會問 LLM_BASE_URL、LLM_MODEL 兩個值（網址、型號），照第 1 章投影片填，按 Create codespace。
4. 等它裝好（終端機最後印出「設定完成。」）。tmux、Python、Claude Code、OpenCode、沙箱都已經裝好，`~/agent` 就是這個資料夾。
5. 照第 1 章把金鑰寫進 `~/.config/caa/key`。

下次回來，到 github.com/codespaces 點原本那一台，不要再建新的，檔案都在原本那一台裡。

金鑰只存在 codespace 裡的 `~/.config/caa/key`（權限 600），不放 secret，也不會進這個 repo。

## 課後想裝在自己電腦

要讓助理下課後一直在（排程叫醒、手機隨時找得到），要一台一直開著的機器。照第 14 章最後的選讀指南在自己電腦上裝：Mac 用 Homebrew 裝 tmux 與 Python 3.10 以上；Windows 先開 WSL2；Linux 另裝 bubblewrap。

## 裡面有什麼

- `herd.py`：第 2 章的起始程式。
- `chapters/chNN/`：第 NN 章用到的程式與練習檔。每章開頭照投影片打一行 `cp`，例如：

  ```sh
  cp ~/agent/chapters/ch03/herd.py ~/agent/
  ```

  改壞了，再 cp 一次就換回課程版。

## 金鑰

金鑰放在 `~/.config/caa/key`（權限 600，只有自己讀得到）。在 codespace 裡照第 1 章建；課後裝在自己電腦，照第 14 章選讀指南建。換金鑰就重寫這個檔。OpenCode 與 `bot.py` 都從那裡讀。不要寫進這個資料夾裡的任何程式。

第 14 章要常駐時會建 `bot.env`（`.gitignore` 已經擋掉，不會被提交）。在自己的電腦上，裡面的 `LLM_API_KEY=` 留空，金鑰照樣從 `~/.config/caa/key` 讀；只有在容器裡跑才要填。`chapters/ch14/bot.env.example` 是格式範例，裡面沒有真的金鑰。
