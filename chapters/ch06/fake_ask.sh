#!/bin/bash
# 假的程式代理人：收到一句話，做到一半停在權限確認框
python3 herd.py report idle
read -r -p "> " line
python3 herd.py report working
echo "收到：$line"
sleep 2
echo " Do you want to proceed?"
echo " ❯ 1. Yes"
echo "   2. No"
read -r answer
