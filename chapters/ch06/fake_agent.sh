#!/bin/bash
# 假的程式代理人：不叫模型，收到一句話就假裝做 3 秒，再回報
python3 herd.py report idle
while read -r -p "> " line; do
  python3 herd.py report working
  echo "收到：$line"
  sleep 3
  echo "[回報] $1：做完了"
  python3 herd.py report done
done
