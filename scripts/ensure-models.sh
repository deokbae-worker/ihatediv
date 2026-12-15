#!/bin/bash
# 모델 상시 적재 (선택): agent-server/.env에 KEEP_MODELS_LOADED=1이면 기획·개발 모델을 둘 다 올려 둔다.
# LM Studio는 자동(JIT) 적재 때 앞 모델을 내리므로(unloadPreviousJITModelOnLoad) 단계가 바뀔 때마다 모델을 다시 올린다.
# lms load로 명시해 올린 모델은 그 규칙을 받지 않아 전환 시간이 없어진다. 대신 두 모델 메모리(약 48GB)를 계속 쓴다.
# start-servers.sh start와 watchdog.sh가 부른다. 꺼져 있으면(기본) 아무것도 하지 않는다.

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$PROJECT_DIR/agent-server/.env"
LMS="$HOME/.lmstudio/bin/lms"

env_value() { grep "^$1=" "$ENV_FILE" 2>/dev/null | head -1 | cut -d'=' -f2- | tr -d "\"'"; }

[ "$(env_value KEEP_MODELS_LOADED)" = "1" ] || exit 0
[ -x "$LMS" ] || exit 0

loaded=$("$LMS" ps --json 2>/dev/null | python3 -c 'import json,sys
try:
    print("\n".join(m.get("identifier", "") for m in json.load(sys.stdin)))
except Exception:
    pass')

for model in "$(env_value PLANNING_MODEL)" "$(env_value DEVELOPMENT_MODEL)"; do
  [ -n "$model" ] || continue
  if ! printf '%s\n' "$loaded" | grep -qxF "$model"; then
    # 식별자를 서버가 부르는 이름과 같게 둔다 (API 요청의 model 값과 맞아야 그 인스턴스를 쓴다)
    if "$LMS" load "$model" --identifier "$model" -y >/dev/null 2>&1; then
      echo "모델 상시 적재: $model"
    else
      echo "모델 상시 적재 실패: $model (메모리가 부족하면 KEEP_MODELS_LOADED=0으로 끄세요)"
    fi
  fi
done
