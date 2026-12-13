"""테스트 공통 설정: 테스트가 실제 GitHub·LLM에 접속하지 않도록 막는다.

모듈을 import하기 전에 토큰을 빈 값으로 정해 둔다(load_dotenv는 이미 정해진 환경변수를 덮어쓰지 않는다).
그러면 GitHubClient.client가 None이 되어, 모킹을 빠뜨린 테스트는 진짜 저장소를 건드리는 대신 오류로 실패한다.
"""
import os

os.environ["GITHUB_TOKEN"] = ""
