#!/usr/bin/env python3
"""
ihatediv 테스트 이슈 생성 스크립트
자동화 흐름 검증을 위한 테스트 이슈를 생성하고 라벨을 변경합니다.
"""

import os
import sys
from github import Github
from dotenv import load_dotenv

# 환경변수 로드
load_dotenv()

def main():
    print("=" * 60)
    print("ihatediv 테스트 이슈 생성 스크립트")
    print("=" * 60)
    
    # GitHub 토큰 확인
    token = os.getenv("GITHUB_TOKEN")
    if not token or token == "your_github_token_here":
        print("❌ 오류: GITHUB_TOKEN이 설정되지 않았습니다.")
        print("   .env 파일에 GITHUB_TOKEN을 설정하세요.")
        sys.exit(1)
    
    # GitHub 클라이언트 초기화
    try:
        g = Github(token)
        repo = g.get_repo("deokbae-worker/ihatediv")
        print(f"✅ 저장소 접속: {repo.full_name}")
    except Exception as e:
        print(f"❌ 오류: 저장소에 접속할 수 없습니다. {e}")
        sys.exit(1)
    
    # 테스트 이슈 생성
    print("\n📝 테스트 이슈를 생성합니다...")
    
    test_cases = [
        {
            "title": "[테스트] 로그인 화면 개편",
            "body": """## 테스트 이슈

이슈를 등록하면 모든 과정이 자동으로 이뤄져야 한다는 목표를 검증하기 위한 테스트입니다.

### 요구사항
- 로그인 화면 UI 개선
- 사용자 경험 향상
- 반응형 디자인 적용

### 기대 효과
- 로그인전환율 증가
- 사용자 만족도 향상

---
*이 이슈는 자동화 흐름 검증을 위해 생성되었습니다.*
""",
            "labels": ["stage/planning"]
        },
        {
            "title": "[테스트] 회원가입 화면 개선",
            "body": """## 테스트 이슈

회원가입 화면 개편 요청입니다.

### 요구사항
- 회원가입 폼 최적화
- 입력 검증 강화
- 모바일 대응

---
*이 이슈는 자동화 흐름 검증을 위해 생성되었습니다.*
""",
            "labels": ["stage/planning"]
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n[{i}/{len(test_cases)}] 이슈 생성 중: {test_case['title']}")
        
        try:
            # 이슈 생성
            issue = repo.create_issue(
                title=test_case["title"],
                body=test_case["body"]
            )
            print(f"  ✅ 이슈 생성 완료: #{issue.number}")
            
            # 라벨 추가
            for label_name in test_case["labels"]:
                try:
                    issue.set_labels([label_name])
                    print(f"  ✅ 라벨 추가: {label_name}")
                except Exception as e:
                    print(f"  ❌ 라벨 추가 실패: {label_name} ({e}")
            
            # 이슈 URL 출력
            print(f"  🔗 이슈 URL: {issue.html_url}")
            
        except Exception as e:
            print(f"  ❌ 이슈 생성 실패: {e}")
    
    # 요약
    print("\n" + "=" * 60)
    print("✅ 테스트 이슈 생성 완료!")
    print("=" * 60)
    print("\n이제 에이전트 서버가 실행 중이라면 자동으로 작업이 시작됩니다.")
    print("에이전트 서버 로그를 확인하세요:")
    print("  tail -f agent-server/logs/agent.log")
    print("\n또는 WebSocket으로 실시간 모니터링:")
    print("  http://localhost:3000 (프론트엔드 보드)")

if __name__ == "__main__":
    main()