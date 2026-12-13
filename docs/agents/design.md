# 디자인 에이전트 (Design Agent)

> 2026-12-13: 기획과 디자인은 **기획 및 디자인 담당자**(`PlanDesignAgent`)가 이어서 실행합니다. 단계 라벨은 두 작업이 모두 끝난 뒤 한 번만 개발 및 배포로 옮깁니다. 모델은 `PLANNING_MODEL`.

## 역할

이슈를 바탕으로 **UI/UX 설계**를 생성하는 에이전트입니다.

## 주요 업무

### 1. 와이어프레임 및 목업
- React + Vite + HTML 기반디자인 문서 생성
- 사용자 flow 정의 및 인터랙션 설명

### 2. 디자인 specification
- 색상 (colors)
- typography (글꼴,글자 크기,줄 간격)
- spacing (여백,그리드,정렬)

## 입력 (Input)

- **이슈**: 요구사항 및 문제 설명
- **이전 단계 결과** (컨텍스트):
  - `planning`: 기획 에이전트의분석 및 user story

## 출력 (Output)

- **디자인 문서**: 이슈에 코멘트로추가
  - 와이어프레임 (HTML 및 CSS)
  - interaction state 설명
  - accessibility 고려

## 다음 단계

디자인문서가완료되면:
- **개발 에이전트**: 디자인문서를 바탕으로 actual code 구현

## 예시

**입력:**
```
이슈: "뷰에 표시되는 동적 개수 및 레벨을 표현하는 방법"

이전 단계 결과:
- planning: 요구사항분석 및 user story 정의

출력 (디자인 문서):
## 디자인문서

### 컴포넌트구조 및 상태관리

1. **View**
   - 동적 컴포넌트목록 및 레벨 표시
   - 각 컴포넌트의 표시/숨김상태

###_interaction 설명

1. **Components**
   - ...

### 디자인 specification

- **Colors**: #2563eb (Primary)
- **Typography**: Font, Size, Weight
- **Spacing**: Margin 및 Grid 시스템
```
