#!/bin/bash
# start_agent_server.sh
# 에이전트 서버를 백그라운드에서 실행

cd "$(dirname "$0")/agent-server"

# 가상환경 활성화
source venv/bin/activate

# 서버 실행 (백그라운드)
nohup uvicorn main:app --host 0.0.0.0 --port 8000 > ../logs/agent-server.log 2>&1 &

echo "에이전트 서버가 시작되었습니다. (PID: $!)"
echo "로그 확인: tail -f logs/agent-server.log"
echo "서버 중단: pkill -f 'uvicorn main:app'"