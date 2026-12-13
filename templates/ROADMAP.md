# ROADMAP.md — 프로젝트 로드맵 및 WBS

프로젝트의 중·장기 마일스톤, 페이즈(Phase)별 목표, 기능 단위 작업 분해 구조(WBS) 및 진행 현황을 관리하는 문서입니다.

- **기준 일자:** YYYY-MM-DD
- **현재 단계:** Phase 1 — MVP 핵심 기능 구축
- **전체 진행률:** `[████░░░░░░] 40%`

---

## 1. 마일스톤 요약 (Milestones)

| Phase | 목표 (Milestone) | 목표 일정 | 상태 | 핵심 산출물 |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 0** | 프로젝트 기반 구축 및 환경 설정 | YYYY.MM W1 ~ W2 | `완료` | Next.js 보일러플레이트, CI/CD, 디자인 토큰 |
| **Phase 1** | MVP 핵심 기능 개발 및 내부 테스트 | YYYY.MM W3 ~ W6 | `진행 중` | 인증/인가, 핵심 도메인 CRUD, 대시보드 |
| **Phase 2** | 베타 오픈 및 성능·접근성 고도화 | YYYY.MM W7 ~ W9 | `예정` | SEO 최적화, Core Web Vitals 개선, 모니터링 연동 |
| **Phase 3** | 정식 출시 및 운영 자동화 | YYYY.MM W10 ~ | `예정` | 결제/알림 연동, E2E 테스트 자동화, 장애 대응 체계 |

---

## 2. 작업 분해 구조 (WBS)

> **상태 표기 기준:** `TODO` (대기) · `IN_PROGRESS` (진행 중) · `REVIEW` (검토 중) · `DONE` (완료) · `BLOCKED` (보류)

### Phase 0. 프로젝트 기반 구축
| WBS ID | 대분류 (Epic) | 작업 항목 (Task) | 담당 | 공수(MD) | 상태 | 비고 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **0.1** | 아키텍처 | Next.js App Router 초기 세팅 및 폴더 구조 확정 | @frontend | 1.0 | `DONE` | `ARCHITECTURE.md` 반영 |
| **0.2** | 코드 품질 | ESLint, Prettier, Husky, GitHub Actions CI 구성 | @frontend | 1.0 | `DONE` | PR 자동 검증 |
| **0.3** | 디자인 시스템 | 컬러·타이포그래피 토큰 및 공통 UI 컴포넌트 구축 | @frontend | 3.0 | `DONE` | `DESIGN_SYSTEM.md` 기준 |

### Phase 1. MVP 핵심 기능 개발
| WBS ID | 대분류 (Epic) | 작업 항목 (Task) | 담당 | 공수(MD) | 상태 | 비고 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1.1** | 인증/인가 | 소셜 로그인 연동 및 미들웨어 기반 라우트 보호 | @frontend | 2.5 | `DONE` | HttpOnly 쿠키 적용 |
| **1.2** | 메인 기능 | 목록 조회(필터/페이지네이션) 및 URL 상태 동기화 | @frontend | 3.0 | `IN_PROGRESS` | `nuqs` 또는 `searchParams` |
| **1.3** | 메인 기능 | 생성·수정 폼 구현 및 Server Actions 검증 연동 | @frontend | 3.0 | `TODO` | `zod` 스키마 검증 |
| **1.4** | 대시보드 | 사용자 요약 통계 카드 및 빈 상태(Empty UI) 처리 | @frontend | 2.0 | `TODO` | Suspense 스트리밍 적용 |

### Phase 2. 베타 오픈 및 고도화
| WBS ID | 대분류 (Epic) | 작업 항목 (Task) | 담당 | 공수(MD) | 상태 | 비고 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **2.1** | 성능 최적화 | 이미지 최적화, 번들 사이즈 분석 및 캐싱 전략 점검 | @frontend | 2.0 | `TODO` | Lighthouse 90점 이상 목표 |
| **2.2** | SEO/접근성 | 동적 메타데이터(`generateMetadata`), 사이트맵, 키보드 내비게이션 | @frontend | 1.5 | `TODO` | WCAG 2.1 AA 기준 |
| **2.3** | 관측성 | 에러 트래킹(Sentry) 및 사용자 행동 분석 이벤트 심기 | @frontend | 1.5 | `TODO` | `RUNBOOK.md` 알림 연동 |

---

## 3. 향후 백로그 (Backlog / Out of Scope)

현재 마일스톤 범위에는 포함되지 않으나 추후 우선순위에 따라 편입할 후보 기능입니다.

- [ ] 다국어(i18n) 지원 및 로컬라이제이션 (`next-intl`)
- [ ] 다크 모드 테마 전환 지원
- [ ] PWA(오프라인 캐싱 및 푸시 알림) 적용
- [ ] 관리자 전용 통계 리포트 내보내기(CSV/PDF)

---

## 4. 변경 이력 (Roadmap History)

| 날짜 | 변경 내용 | 사유 |
| :--- | :--- | :--- |
| YYYY-MM-DD | 초안 작성 (Phase 0 ~ Phase 3 정의) | 프로젝트 킥오프 |
| YYYY-MM-DD | 다크 모드 항목을 Phase 1에서 백로그로 이동 | MVP 출시 일정 준수 |
