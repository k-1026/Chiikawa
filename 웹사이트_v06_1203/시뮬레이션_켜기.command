#!/bin/zsh
# 내 컴퓨터 시뮬레이션 사이트를 켠다. 이 파일을 두 번 눌러 실행하고, 끝낼 때는 이 창을 닫는다.
# '동작 따라 하기'(힉스필드 MCP)도 켠다. 이 컴퓨터(localhost)에서 최고관리자로 로그인했을 때만 보인다.
cd "${0:A:h}" || exit 1
export PATH="$HOME/.local/bin:$PATH:/usr/local/bin:/opt/homebrew/bin"   # claude, codex
export LOCAL_MOTION=1
export LOCAL_CLAUDE=1   # 기획 글을 API 키 대신 이 컴퓨터의 Claude 구독으로 쓴다
export LOCAL_GPT=1      # 굿즈 시안 그림을 API 키 대신 이 컴퓨터에 로그인된 ChatGPT 계정(Codex)으로 그린다
# 이 컴퓨터에는 파이썬이 여러 개 있을 수 있다. 사이트에 필요한 부품(dotenv, psycopg)이 있는 파이썬을 고른다.
PY=""
for candidate in /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /usr/local/bin/python3 $(which -a python3 2>/dev/null); do
  if [ -x "$candidate" ] && "$candidate" -c "import dotenv, psycopg" >/dev/null 2>&1; then PY="$candidate"; break; fi
done
if [ -z "$PY" ]; then
  echo "필요한 파이썬 부품(python-dotenv, psycopg)을 찾지 못했어요. Claude 에게 설치를 요청해 주세요."
  read -k1 "?아무 키나 누르면 닫혀요."; exit 1
fi
# python.org 파이썬은 인증서를 따로 설치해야 보안 주소(Gemini 등)에 연결된다. 설치된 certifi 인증서를 쓰게 한다.
CERT=$("$PY" -c "import certifi;print(certifi.where())" 2>/dev/null)
[ -n "$CERT" ] && export SSL_CERT_FILE="$CERT"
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
exec "$PY" -u backend/server_v06.py --host 127.0.0.1 --port $PORT
