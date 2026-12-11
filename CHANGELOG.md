# Changelog

이 프로젝트의 모든 주요 변경 사항은 이 파일에 기록됩니다.
형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를 기반으로 하며, 버전 관리는 [Semantic Versioning](https://semver.org/lang/ko/)을 따릅니다.

## [Unreleased]

---

## [0.2.0] - 2026-12-11

### Added
- 대시보드 REST API: `GET /api/issues` (이슈 목록 + 단계 라벨 매핑), `POST /api/update-stage` (단계 변경)
- WebSocket 실시간 업데이트 브로드캐스트 (`issue_updated` 이벤트)
- 탭 내비게이션 통합 (작업보드 · 흐름도 · 성과 지표 3개 뷰)
- `GITHUB_REPO` 환경 변수 (대시보드에서 조회할 저장소, 기본값 `deokbae-worker/ihatediv`)

### Changed
- 앱 레이아웃 스타일 추가 (헤더, 탭 내비게이션, 콘텐츠 영역)

---

## [0.1.0] - 2026-12-11

### Added
- 프로젝트 초기 구조 구성 (React + Vite 프론트엔드, FastAPI 에이전트 서버)
- 멀티 에이전트 시스템 (기획, 디자인, 개발, QA, 배포)
- GitHub API 연동 (이슈, 라벨, PR 관리)
- LLM 클라이언트 (LM Studio / Ollama)
