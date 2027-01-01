// OpenCode 的狀態回報：事件發生時呼叫 herd.py report，跟 Claude Code 的鉤子做同一件事。
// 用畫面這一側的外掛（tui）：它跟 OpenCode 的畫面在同一個分頁裡，才有自己的分頁編號（TMUX_PANE）。
import { Plugin } from "@opencode/plugin/tui"
import { execFile } from "node:child_process"
import { fileURLToPath } from "node:url"

const PYTHON = "python3"                                                    // course.py hooks 會換成這台電腦上 Python 的完整路徑
const HERD = fileURLToPath(new URL("../../../herd.py", import.meta.url))   // agent 資料夾裡的 herd.py

// OpenCode 的事件 → herd.py 的狀態
const STATE = {
  "session.execution.started": "working",
  "permission.asked": "blocked",
  "permission.replied": "working",
  "form.created": "blocked",
  "form.replied": "working",
  "session.execution.succeeded": "done",
  "session.execution.failed": "done",
  "session.execution.interrupted": "done",
}

export default Plugin.define({
  id: "herd.report",
  setup(context) {
    let queue = Promise.resolve()
    const report = (state) => {                 // 一個接一個跑，先發生的先寫
      queue = queue.then(() => new Promise((ok) => execFile(PYTHON, [HERD, "report", state], { windowsHide: true }, () => ok())))
    }
    // 剛打開要等模型設定載入，太早送話會跳出「連接供應商」的視窗，所以模型好了才報閒置
    const ready = setInterval(() => {
      if (context.ui.model && !context.ui.model.current()) return
      clearInterval(ready)
      report("idle")
    }, 300)
    const stop = context.data.listen(({ details }) => {
      const state = STATE[details.type]
      const route = context.ui.router.current()
      // 事件是所有分頁共用的，只報這個分頁正在看的那段對話（子代理算在原本那段）
      if (state && route.type === "session" && context.data.session.root(details.data.sessionID) === route.sessionID) {
        clearInterval(ready)
        report(state)
      }
    })
    return () => { clearInterval(ready); stop() }
  },
})
