#!/usr/bin/env bash
set -e
pkill -f "python3 -u bot.py" || true
pkill -f "python3 -u alert_watcher.py" || true
nohup python3 -u bot.py > bot.log 2>&1 &
nohup python3 -u alert_watcher.py > watcher.log 2>&1 &
sleep 2
ps aux | grep -E "bot.py|alert_watcher.py" | grep -v grep
