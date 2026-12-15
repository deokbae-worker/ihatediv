#!/bin/bash
# ihatediv 한 번에 설정·실행 스크립트 (여러 번 실행해도 안전합니다)
# 사용법: ./scripts/setup.sh
#
# 하는 일: 필수 도구 확인 → 파이썬 환경 → 프런트 패키지 → .env 점검 → LM Studio 서버 → 서버 시작 → 상태 확인
# 비밀값(.env의 값)은 화면에 출력하지 않고, 비어 있는지만 확인합니다.

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$PROJECT_DIR/agent-server/.env"
LMS="$HOME/.lmstudio/bin/lms"
PROBLEMS=0

step() { echo ""; echo "▶ $1"; }
ok()   { echo "  ✅ $1"; }
warn() { echo "  ⚠️  $1"; PROBLEMS=$((PROBLEMS + 1)); }

step "1/7 필수 도구 확인"
for tool in python3 node npm caddy tailscale gh git; do
  if command -v "$tool" >/dev/null 2>&1; then ok "$tool"; else warn "$tool 이(가) 없습니다 (brew install 로 설치하세요)"; fi
done
if [ -x "$LMS" ]; then ok "lms (LM Studio 명령)"; else warn "LM Studio 명령($LMS)이 없습니다. LM Studio 앱을 한 번 실행하세요"; fi

step "2/7 파이썬 환경 (agent-server/venv)"
cd "$PROJECT_DIR/agent-server" || exit 1
if [ ! -d venv ]; then python3 -m venv venv && ok "venv 만듦"; fi
venv/bin/python -m pip install -q -r requirements.txt && ok "파이썬 패키지 설치 완료" || warn "파이썬 패키지 설치 실패"

step "3/7 프런트 패키지 (frontend/node_modules)"
cd "$PROJECT_DIR/frontend" || exit 1
if [ ! -d node_modules ]; then
  npm ci --silent && ok "npm 패키지 설치 완료" || warn "npm 패키지 설치 실패"
else
  ok "이미 설치됨"
fi

step "4/7 환경 파일 (agent-server/.env)"
if [ ! -f "$ENV_FILE" ]; then
  cp "$PROJECT_DIR/agent-server/.env.example" "$ENV_FILE"
  warn ".env가 없어서 예시 파일을 복사했습니다. 아래 값을 채운 뒤 다시 실행하세요"
fi
for key in GITHUB_TOKEN IHATEDIV_API_KEY PLANNING_MODEL DEVELOPMENT_MODEL; do
  value=$(grep "^${key}=" "$ENV_FILE" | head -1 | cut -d'=' -f2-)
  case "$value" in
    ""|your_github_token_here|your-secret-api-key-here) warn "$key 값이 비어 있습니다 (agent-server/.env 에 입력)";;
    *) ok "$key 설정됨";;
  esac
done

step "5/7 LM Studio 서버 (포트 1234, JIT 자동 로드)"
if curl -s -o /dev/null --max-time 3 http://127.0.0.1:1234/v1/models; then
  ok "LM Studio 서버 실행 중"
elif [ -x "$LMS" ]; then
  "$LMS" server start --port 1234 >/dev/null 2>&1 && ok "LM Studio 서버를 켰습니다" || warn "LM Studio 서버를 켜지 못했습니다 (앱에서 Model Server → Status 를 Running 으로)"
fi
if [ -x "$LMS" ]; then
  loaded=$("$LMS" ps 2>/dev/null | grep -ci "ready\|idle\|loaded")
  # 에이전트가 한 번이라도 돌면 JIT가 모델을 자동으로 올려 두므로(TTL 동안 유지) 문제로 세지 않고 안내만 한다
  [ "${loaded:-0}" -gt 0 ] && echo "  ℹ️  모델이 올라와 있습니다(에이전트가 쓴 자동 로드면 정상). 직접 올린 것이라면 JIT가 관리하도록 내리세요: $LMS unload --all"
fi

step "6/7 서버 시작 (백엔드·화면 빌드·Caddy·Tailscale Serve)"
cd "$PROJECT_DIR" || exit 1
# 에이전트가 작업 중이면 다시 켜지 않는다 (작업이 끊기지 않게, 끝난 뒤 setup을 다시 실행)
if ./scripts/start-servers.sh restart 2>&1 | tail -3 | tee /dev/stderr | grep -q "멈추지 않았습니다"; then
  warn "에이전트가 작업 중이라 서버를 다시 켜지 않았습니다. 작업이 끝난 뒤 setup을 다시 실행하세요."
fi

step "7/7 상태 확인"
sleep 4
code=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/)
[ "$code" = "200" ] && ok "대시보드 응답 200" || warn "대시보드 응답이 $code 입니다 (logs/backend.log, logs/caddy.log 확인)"
./scripts/start-servers.sh status

echo ""
if [ "$PROBLEMS" -eq 0 ]; then
  echo "🎉 설정 완료. 대시보드: $(tailscale serve status 2>/dev/null | grep -o 'https://[^ ]*' | head -1)"
else
  echo "⚠️  확인할 항목이 ${PROBLEMS}개 있습니다. 위의 ⚠️ 줄을 해결한 뒤 ./scripts/setup.sh 를 다시 실행하세요."
fi
