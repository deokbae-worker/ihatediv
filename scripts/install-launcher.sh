#!/bin/bash
# 실행 앱 만들기 (선택): 더블클릭하면 터미널이 열려 서버를 켜고 대시보드를 여는 "ihatediv on.app"을 만든다.
# 사용법: ./scripts/install-launcher.sh [만들 폴더]   (기본: ~/Applications, Launchpad·Spotlight에서 "ihatediv on"으로 찾을 수 있다)
# 프로젝트 폴더를 옮겼으면 다시 실행해 새 위치로 만든다.

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TARGET_DIR="${1:-$HOME/Applications}"
APP="$TARGET_DIR/ihatediv on.app"
mkdir -p "$TARGET_DIR"

# AppleScript 문자열 안에 넣을 수 있게 경로의 역슬래시와 큰따옴표를 피한다
ESCAPED=$(printf '%s' "$PROJECT_DIR" | sed 's/\\/\\\\/g; s/"/\\"/g')

if osacompile -o "$APP" <<SCRIPT
-- 터미널 창을 열어 ihatediv 서버를 켜고(이미 켜져 있으면 상태만 보이고) 대시보드를 엽니다.
tell application "Terminal"
	activate
	do script "cd " & quoted form of "$ESCAPED" & " && ./scripts/ihatediv on && ./scripts/ihatediv open"
end tell
SCRIPT
then
  echo "✅ 실행 앱을 만들었습니다: $APP"
  echo "   더블클릭하면 서버를 켜고 대시보드를 엽니다. 처음 실행할 때 터미널 제어를 허용해 주세요."
else
  echo "⚠️  실행 앱을 만들지 못했습니다 (osacompile 오류)"
  exit 1
fi
