#!/bin/zsh
# 내 컴퓨터 전용: 이 컴퓨터에 로그인한 Claude Code·Codex 구독으로 실행한다. 배포 서버에서는 쓰지 않는다.
cd "$(dirname "$0")" || exit 1
PY=python3; [ -x .venv/bin/python3 ] && PY=.venv/bin/python3
LOCAL_SUBSCRIPTION=1 "$PY" -u backend/server_v06.py --host 127.0.0.1 --port 8010
