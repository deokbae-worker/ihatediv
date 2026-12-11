# 배포 에이전트 (Deploy Agent)

## 역할

**代码merge及deploy**를 담당하는 에이전트입니다.

## 주요 업무

### 1. 코드 merge及PR管理
- QA通过된 PR을 main에 merge
- CI/CD pipeline触发

### 2. 배포监控
-部署状态监控
-失败시 rollback

## 입력 (Input)

- **이슈**: 요구사항及문제 설명
- **이전 단계 결과** (컨텍스트):
  - `planning`: 기획及설계文档
  - `design`: UI/UX设计
  - `development`: 代码实现
  - `qa`: 테스트及리뷰结果 (pass判断)

## 출력 (Output)

- **배포结果**: 이슈에 코멘트로追加
  - 배포成功及URL
  - 실패시错误原因及rollback

## 다음 단계

배포가成功하면:
- 이슈를 **closed**로处理 (또는"完成"라벨追加)

## 예시

**입력:**
```
이슈: "API 实现"

이전 단계 결과:
- planning: 요구사항分析
- design: 디자인文档
- development: 代码实现 (PR)
- qa: 테스트通过

출력 (배포):
## 🚀 배포

이슈 #1019의 작업이 deploy되었습니다.

### Deploy 结果
- **Environment**: Production
- **URL**: https://example.com
- **Commit**: abc123..def456 (main)
- **Duration**: 2분

### CI/CD Pipeline
✅ Build及Push (GitHub Actions)
✅ Test (unit, integration)
✅ Deploy (Vercel etl.)
