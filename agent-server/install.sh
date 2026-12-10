#!/bin/bash

# ihatediv Agent Server 설치 스크립트
# Mac Mini에서 실행하기 위한 자동화된 설치 스크립트

set -e

echo "=== ihatediv Agent Server 설치 시작 ==="

# 1. Python 버전 확인
echo "1. Python 버전 확인 중..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3가 설치되어 있지 않습니다."
    echo "   brew install python3를 실행해주세요."
    exit 1
fi

PYTHON_VERSION=$(python3 --version)
echo "   ✓ Python 버전: $PYTHON_VERSION"

# 2. 가상환경 생성
echo "2. 가상환경 생성 중..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "   ✓ 가상환경 생성 완료"
else
    echo "   ✓ 가상환경이 이미 존재합니다"
fi

# 3. 의존성 설치
echo "3. 의존성 설치 중..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
echo "   ✓ 의존성 설치 완료"

# 4. 환경 변수 파일 생성
echo "4. 환경 변수 파일 생성 중..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "   ✓ .env 파일 생성 완료"
    echo "   ⚠️  .env 파일을 수정하여 설정을 완성해주세요"
else
    echo "   ✓ .env 파일이 이미 존재합니다"
fi

# 5. 실행 스크립트 생성
echo "5. 실행 스크립트 생성 중..."
cat > run_server.sh << 'EOF'
#!/bin/bash
source venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000
EOF

chmod +x run_server.sh
echo "   ✓ 실행 스크립트 생성 완료"

# 6. systemd 서비스 파일 생성 (Linux용)
echo "6. systemd 서비스 파일 생성 중..."
cat > ihatediv-agent.service << 'EOF'
[Unit]
Description=ihatediv Agent Server
After=network.target

[Service]
Type=simple
User=%i
WorkingDirectory=%h/ihatediv/agent-server
Environment="PATH=%h/ihatediv/agent-server/venv/bin"
ExecStart=%h/ihatediv/agent-server/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF

echo "   ✓ systemd 서비스 파일 생성 완료"

# 7. launchd 서비스 파일 생성 (macOS용)
echo "7. launchd 서비스 파일 생성 중..."
cat > com.ihatediv.agent-server.plist << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.ihatediv.agent-server</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/$(whoami)/ihatediv/agent-server/venv/bin/uvicorn</string>
        <string>main:app</string>
        <string>--host</string>
        <string>0.0.0.0</string>
        <string>--port</string>
        <string>8000</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/ihatediv-agent.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/ihatediv-agent.error.log</string>
</dict>
</plist>
EOF

echo "   ✓ launchd 서비스 파일 생성 완료"

echo ""
echo "=== 설치 완료 ==="
echo ""
echo "다음 단계:"
echo "1. .env 파일을 수정하여 설정을 완성하세요"
echo "2. ./run_server.sh를 실행하여 서버를 시작하세요"
echo "3. 또는 systemd/launchd 서비스를 등록하여 자동으로 실행되도록 설정하세요"
echo ""