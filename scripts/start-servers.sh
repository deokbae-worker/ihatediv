#!/bin/bash
# ihatediv 서버 시작 스크립트
# 사용법: ./scripts/start-servers.sh [start|stop|restart|status] [--force]
# stop·restart는 에이전트가 작업 중이면 멈춘다 (--force로 넘김). PR 감시만 있으면 멈추지 않는다: 다시 켜면 복구 순찰이 이어 붙인다

set -e

PROJECT_DIR="/Users/ryushin0/Documents/Archive/Workspace/ihatediv"
LOG_DIR="$PROJECT_DIR/logs"
mkdir -p "$LOG_DIR"

FORCE=0
[ "$2" = "--force" ] && FORCE=1

# 시작·중지는 한 번에 하나만 한다 (감시 watchdog.sh가 이 잠금을 보고, 사람이 다시 켜는 도중에 겹쳐 켜지 않는다).
# restart 안에서 부르는 stop·start는 이미 잠금을 가진 것으로 본다. 10분 넘은 잠금은 죽은 것으로 보고 지운다
SERVERS_LOCK="/tmp/ihatediv-servers.lock"
if [ "${1:-start}" != "status" ] && [ -z "$IHD_SERVERS_LOCK_HELD" ]; then
  if [ -d "$SERVERS_LOCK" ] && [ -n "$(find "$SERVERS_LOCK" -maxdepth 0 -mmin +10 2>/dev/null)" ]; then
    rmdir "$SERVERS_LOCK" 2>/dev/null
  fi
  if ! mkdir "$SERVERS_LOCK" 2>/dev/null; then
    echo "⏸️  다른 서버 시작·중지 작업이 진행 중입니다. 잠시 뒤 다시 실행하세요."
    exit 3
  fi
  export IHD_SERVERS_LOCK_HELD=1
  trap 'rmdir "$SERVERS_LOCK" 2>/dev/null' EXIT
fi

# 에이전트가 지금 실행 중이거나, 대기열에 작업이 있거나, 모델이 PR을 고치는 중이면 그 내용을 출력하고 0을 돌려준다 (서버가 꺼져 있으면 1)
busy_work() {
  local key
  key=$(grep '^IHATEDIV_API_KEY=' "$PROJECT_DIR/agent-server/.env" 2>/dev/null | head -1 | cut -d'=' -f2- | tr -d "\"'")
  curl -s -m 3 -H "X-API-Key: $key" http://127.0.0.1:8000/api/status 2>/dev/null | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(1)
cur, queued, fixing = d.get("current"), d.get("queued") or [], d.get("fixing") or []
if not cur and not queued and not fixing:
    sys.exit(1)
if cur:
    print("  실행 중:", cur.get("repo"), "#" + str(cur.get("issue")), "(" + str(cur.get("stage")) + ")")
for q in queued:
    print("  대기열:", q)
for f in fixing:
    print("  PR 수정 중:", f)
'
}

# 작업 중이면 멈춘다 (--force면 넘긴다)
guard_busy() {
  [ "$FORCE" = 1 ] && return 0
  if busy_work; then
    echo "⏸️  에이전트가 작업 중이라 서버를 멈추지 않았습니다. 끝난 뒤 다시 하거나, 그래도 멈추려면 --force를 붙이세요."
    echo "   (--force로 멈춰도 다시 켜면 복구 순찰이 끊긴 작업을 처음부터 다시 시작합니다)"
    exit 2
  fi
}

case "${1:-start}" in
  start)
    echo "🚀 ihatediv 서버 시작 중..."

    # 콘솔 로그가 5MB를 넘었으면 .1로 넘긴다 (직전 파일 하나만 남김)
    for _log in "$LOG_DIR/backend.log" "$LOG_DIR/caddy.log"; do
      if [ -f "$_log" ] && [ "$(stat -f%z "$_log")" -ge 5242880 ]; then
        mv -f "$_log" "$_log.1"
      fi
    done

    # 0. LM Studio 서버 (에이전트가 쓰는 LLM, 포트 1234): 꺼져 있으면 켠다. 모델은 에이전트가 부를 때 JIT로 올라간다
    LMS="$HOME/.lmstudio/bin/lms"
    # 꺼져 있으면 "The server is not running."이라고 나오므로 "running"만 찾으면 켜진 것으로 잘못 본다 (2026-12-18 발견)
    if [ -x "$LMS" ] && ! "$LMS" server status 2>&1 | grep -q "running on port"; then
      echo "  → LM Studio 서버 시작 (포트 1234)..."
      "$LMS" server start --port 1234 >/dev/null 2>&1 || echo "  ⚠️  LM Studio 서버를 켜지 못했습니다 (앱에서 Model Server를 켜 주세요)"
    fi

    # 모델 상시 적재(KEEP_MODELS_LOADED=1일 때만): qwen 하나를 문맥 131072로 올려 첫 적재 시간을 없앤다
    "$PROJECT_DIR/scripts/ensure-models.sh" || true

    # 1. 백엔드 (FastAPI, 포트 8000)
    echo "  → 백엔드 시작 (포트 8000)..."
    cd "$PROJECT_DIR/agent-server"
    # 127.0.0.1로만 연다: 외부(같은 Wi-Fi 등)는 직접 못 들어오고 같은 맥의 Caddy만 연결한다
    nohup venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000 >> "$LOG_DIR/backend.log" 2>&1 &
    echo $! > "$LOG_DIR/backend.pid"

    # 2. 프론트엔드 빌드 (정적 파일 서빙용)
    echo "  → 프론트엔드 빌드 중..."
    cd "$PROJECT_DIR/frontend"
    npm run build > "$LOG_DIR/build.log" 2>&1

    # 3. Caddy (리버스 프록시, 포트 8080)
    # Caddy가 /api/* 요청에 주입할 API Key를 .env에서 읽는다 (브라우저 미노출)
    if [ -f "$PROJECT_DIR/agent-server/.env" ]; then
      _key=$(grep '^IHATEDIV_API_KEY=' "$PROJECT_DIR/agent-server/.env" | head -1 | cut -d'=' -f2-)
      # 값 양 끝의 따옴표 제거 (단일/이중 모두 처리)
      _key="${_key%\"}"; _key="${_key#\"}"
      _key="${_key%\'}"; _key="${_key#\'}"
      export IHATEDIV_API_KEY="$_key"
    fi

    echo "  → Caddy 시작 (포트 8080)..."
    caddy start --config "$PROJECT_DIR/scripts/Caddyfile" >> "$LOG_DIR/caddy.log" 2>&1 &
    echo $! > "$LOG_DIR/caddy.pid"

    # 4. Tailscale Serve (포트 8080을 tailnet 안에서만 노출, 인터넷 공개 Funnel은 쓰지 않음)
    # Funnel은 주소만 알면 누구나 API를 쓸 수 있어 끈다 (2026-12-13 결정)
    echo "  → Tailscale Serve 설정 중 (tailnet 전용)..."
    tailscale funnel reset > "$LOG_DIR/tailscale.log" 2>&1 || true
    tailscale serve --bg 8080 >> "$LOG_DIR/tailscale.log" 2>&1 || true

    echo "✅ 모든 서버가 시작되었습니다."
    echo "  → https://ryushin0-macbookpro.tail82a564.ts.net/"
    ;;

  restart)
    guard_busy
    "$0" stop --force
    # exec로 바꾸면 이 셸의 잠금 해제(trap)가 돌지 않으므로 그냥 부른다
    "$0" start
    ;;

  stop)
    guard_busy
    echo "🛑 서버 중지 중..."

    # PID 파일에서 프로세스 종료
    for pidfile in "$LOG_DIR"/*.pid; do
      if [ -f "$pidfile" ]; then
        pid=$(cat "$pidfile")
        if kill -0 "$pid" 2>/dev/null; then
          kill "$pid" 2>/dev/null || true
        fi
        rm -f "$pidfile"
      fi
    done

    # Caddy 중지
    caddy stop 2>/dev/null || true

    echo "✅ 모든 서버가 중지되었습니다."
    ;;

  status)
    echo "📊 서버 상태:"
    echo ""

    # 백엔드
    if lsof -i :8000 >/dev/null 2>&1; then
      echo "  ✅ 백엔드 (포트 8000): 실행 중"
    else
      echo "  ❌ 백엔드 (포트 8000): 중지됨"
    fi

    # 프론트엔드 (정적 파일)
    if [ -d "$PROJECT_DIR/frontend/dist" ]; then
      echo "  ✅ 프론트엔드 빌드: 존재"
    else
      echo "  ❌ 프론트엔드 빌드: 없음 (npm run build 실행 필요)"
    fi

    # Caddy
    if lsof -i :8080 >/dev/null 2>&1; then
      echo "  ✅ Caddy (포트 8080): 실행 중"
    else
      echo "  ❌ Caddy (포트 8080): 중지됨"
    fi

    # Docker와 개발 실행 이미지: 없으면 개발·디자인 기준 작성이 멈춘다 (서버의 시작 전 점검과 같은 항목)
    if docker info >/dev/null 2>&1; then
      echo "  ✅ Docker: 연결됨"
      images=$(docker image ls --format '{{.Repository}}' 2>/dev/null)
      for image in ihatediv-agent ihatediv-designer; do
        if echo "$images" | grep -qx "$image"; then
          echo "  ✅ 실행 이미지 $image: 있음"
        else
          echo "  ❌ 실행 이미지 $image: 없음 (개발이 멈춤)"
        fi
      done
    else
      echo "  ❌ Docker: 연결 안 됨 (colima start, 개발이 멈춤)"
    fi

    # Tailscale: Serve(tailnet 전용)만 켜져 있어야 하고, Funnel(인터넷 공개)은 꺼져 있어야 한다
    if tailscale funnel status 2>/dev/null | grep -q "Funnel on"; then
      echo "  ⚠️  Tailscale Funnel: 켜져 있음 (인터넷에 공개됨, 끄세요)"
    else
      echo "  ✅ Tailscale Funnel: 꺼짐 (tailnet 전용)"
    fi
    ;;

  *)
    echo "사용법: $0 {start|stop|restart|status} [--force]"
    exit 1
    ;;
esac
