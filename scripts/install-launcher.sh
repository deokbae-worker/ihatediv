#!/bin/bash
# 실행 앱 만들기: scripts/ihatediv-on.applescript 로 "ihatediv on.app"을 만든다.
# 사용법: ./scripts/install-launcher.sh [만들 폴더]
#   폴더를 주지 않으면 프로젝트 맨 위에 만든다 (저장소에 들어 있는 앱을 다시 만들 때).
#   응용 프로그램에 두려면: ./scripts/install-launcher.sh ~/Applications  (Launchpad·Spotlight에서 "ihatediv on")
# 앱은 자기 위치에서 프로젝트를 찾고, 다른 폴더로 옮겼으면 setup.sh가 등록한 ~/.local/bin/ihatediv 를 쓴다.

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TARGET_DIR="${1:-$PROJECT_DIR}"
APP="$TARGET_DIR/ihatediv on.app"
mkdir -p "$TARGET_DIR"

if osacompile -o "$APP" "$PROJECT_DIR/scripts/ihatediv-on.applescript"; then
  echo "✅ 실행 앱을 만들었습니다: $APP"
  echo "   더블클릭하면 서버를 켜고 대시보드를 엽니다. 처음 실행할 때 터미널 제어를 허용해 주세요."
else
  echo "⚠️  실행 앱을 만들지 못했습니다 (osacompile 오류)"
  exit 1
fi
