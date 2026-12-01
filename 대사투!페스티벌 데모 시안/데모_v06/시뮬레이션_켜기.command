#!/bin/zsh
# 내 컴퓨터 시뮬레이션 사이트를 켠다. 이 파일을 두 번 눌러 실행하고, 끝낼 때는 이 창을 닫는다.
# '동작 따라 하기'(힉스필드 MCP)도 켠다. 이 컴퓨터(localhost)에서 최고관리자로 로그인했을 때만 보인다.
cd "${0:A:h}" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export LOCAL_MOTION=1
PORT=8002
if lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then
  echo "이미 켜져 있어요. 브라우저만 열게요."
  echo "마스코트 챌린지 영상 칸이 안 보이면, 켜져 있는 서버 창을 닫고 이 파일을 다시 실행하세요."
  open "http://localhost:$PORT/index_v06.html"
  exit 0
fi
command -v claude >/dev/null || echo "주의: claude 명령을 찾지 못했어요. '동작 따라 하기'는 Claude Code 가 설치·로그인되어 있어야 해요."
(sleep 2; open "http://localhost:$PORT/index_v06.html") &
echo "시뮬레이션 사이트를 켜요: http://localhost:$PORT/index_v06.html"
echo "끝내려면 이 창을 닫으세요."
exec python3 -u backend/server_v06.py --host 127.0.0.1 --port $PORT
