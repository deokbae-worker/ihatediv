# 디자인 에이전트 (Design Agent)

## 역할

이슈를 바탕으로 **UI/UX 설계**를 생성하는 에이전트입니다.

## 주요 업무

### 1. 와이어프레임及목업
- React + Vite + HTML 기반的设计文档生成
- 사용자 flow定义及交互说明

### 2. 디자인 specification
- 색상 (colors)
- typography (字体,字号,行高)
- spacing (余白,网格,정렬)

## 입력 (Input)

- **이슈**: 요구사항及문제 설명
- **이전 단계 결과** (컨텍스트):
  - `planning`: 기획 에이전트의分析及user story

## 출력 (Output)

- **디자인 문서**: 이슈에 코멘트로追加
  - 와이어프레임 (HTML及CSS)
  - interaction state说明
  - accessibility考虑

## 다음 단계

设计文档가完成되면:
- **개발 에이전트**: 设计文档를 바탕으로 actual code实现

## 예시

**입력:**
```
이슈: "뷰에 표시되는 동적 개수及层级을 표현하는 방법"

이전 단계 결과:
- planning: 요구사항分析及user story定义

출력 (디자인 문서):
## 🎨 디자인文档

### 컴포넌트结构及状态管理

1. **View**
   - 动态成分列表及层级表示
   - 各组件的显示/隐藏状态

###_interaction说明

1. **Components**
   - ...

### 디자인 specification

- **Colors**: #2563eb (Primary)
- **Typography**: Font, Size, Weight
- **Spacing**: Margin及Grid系统
```
