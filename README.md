# 駕馭程式代理人進階：學員範本

這是課程「駕馭程式代理人進階：擁有專屬的 AI 代理」的學員檔案。整個資料夾就是你的工作資料夾 `~/agent`。

## 上課怎麼用

在自己的電腦做（Mac、Windows、Linux 都可以，Windows 不需要 WSL2）：

1. 照第 1 章投影片裝 Python 3.10 以上、git、分頁工具（Mac 與 Linux 是 tmux，Windows 是 psmux）、Claude Code 或 OpenCode。
2. 把這個 repo 抓到家目錄底下的 `agent` 資料夾，進到裡面。
3. 打 `python3 course.py setup`，貼上金鑰、網址、型號。
4. 打 `python3 course.py check`，它會說還缺什麼。

不想在自己的電腦裝，可以改用 GitHub Codespaces：按綠色的 Code → Codespaces → Create codespace on main，等終端機印出「設定完成。」，再從第 3 步開始。先到 github.com/settings/codespaces 把 Default idle timeout 改成 240。下次回來到 github.com/codespaces 點原本那一台，不要再建新的。

## 裡面有什麼

- `herd.py`：第 2 章的起始程式。
- `chapters/chNN/`：第 NN 章用到的程式與練習檔。每章開頭照投影片打一行，例如：

  ```sh
  python3 course.py copy ch03
  ```

  改壞了，再打一次就換回課程版。

- `course.py`：Mac、Windows、Linux 共用的小幫手，不加參數就印出用法。

## 更新課程檔

開課後課程檔有修改時，在 `~/agent` 裡打：

```sh
python3 course.py update
```

它只換 `chapters/`、`course.py` 和說明檔。你正在用的程式、助理的資料夾、金鑰都不動，換下來的舊檔留在 `old-course/`。接著打 `python3 course.py copy` 加章號，才會換上那一章的新版，自己改過的先另存。

不要用 `git pull`：這個 repo 每次改版都整個換掉，拉下來會衝突。

## 金鑰

金鑰放在家目錄的 `.config/caa/key`。`python3 course.py setup` 會建好，換金鑰就再打一次。OpenCode 與 `bot.py` 都從那裡讀。不要寫進這個資料夾裡的任何程式。

第 14 章要常駐時會建 `bot.env`（`.gitignore` 已經擋掉，不會被提交）。在自己的電腦上，裡面 `LLM_` 開頭的三行都留空，照樣讀第 1 章 `setup` 寫好的值；只有放上小主機的容器才要填。`chapters/ch14/bot.env.example` 是格式範例，裡面沒有真的金鑰。
