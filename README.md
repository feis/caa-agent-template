# 駕馭程式代理人進階：學員範本

這是課程「駕馭程式代理人進階：擁有專屬的 AI 代理」的學員檔案。整個資料夾就是你的工作資料夾 `~/agent`。

## 拿到檔案

二選一：

```sh
git clone https://github.com/feis/caa-agent-template.git ~/agent
```

或在 GitHub 頁面按 Code → Download ZIP，解開後把資料夾改名、放到家目錄成為 `~/agent`。

## 要裝的

第一次上課開頭，大家一起現場安裝，不用先在家裝。帶自己的電腦來，Mac、Windows（用 WSL2）、Linux 都可以。照第 1 章的安裝頁裝好：

- tmux 3.4 以上（`tmux -V`）
- Python 3.10 以上（`python3 --version`）
- Claude Code、OpenCode，至少裝一個（官方安裝指令）
- Linux 與 WSL2 另裝 bubblewrap（第 10 章的沙箱用）

## 裡面有什麼

- `herd.py`：第 2 章的起始程式。
- `chapters/chNN/`：第 NN 章用到的程式與練習檔。每章開頭照投影片打一行 `cp`，例如：

  ```sh
  cp ~/agent/chapters/ch03/herd.py ~/agent/
  ```

  改壞了，再 cp 一次就換回課程版。

## 金鑰

金鑰放在 `~/.config/caa/key`（權限 600，只有自己讀得到），照第 1 章的投影片建，OpenCode 與 `bot.py` 都從那裡讀。不要寫進這個資料夾裡的任何程式，也不要 `export` 在終端機的設定檔裡。

第 14 章要常駐時會建 `bot.env`（`.gitignore` 已經擋掉，不會被提交）。在自己的電腦上，裡面的 `LLM_API_KEY=` 留空，金鑰照樣從 `~/.config/caa/key` 讀；只有在容器裡跑才要填。`chapters/ch14/bot.env.example` 是格式範例，裡面沒有真的金鑰。
