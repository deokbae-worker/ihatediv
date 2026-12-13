# ihatediv 프론트엔드

이슈 대시보드(10단계 칸반 보드). React 19 + TypeScript + Vite + Tailwind. 전체 구조는 [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), 화면 규칙은 루트 `AGENTS.md` 8장을 보세요.

```bash
npm install
npm run dev            # 개발 서버 (/api, /ws는 localhost:8000으로 프록시, API 키는 IHATEDIV_API_KEY 환경변수)
npm run lint           # oxlint
npm test -- --run      # Vitest (+ axe 접근성)
npm run build          # tsc -b && vite build
npm run test:e2e       # Playwright
npm run generate-types # 백엔드 OpenAPI → src/types/api.d.ts
```

> 아래는 Vite 템플릿이 만든 기본 안내입니다(오래 남아 있던 부분이며 린트 설정 참고용).

---

# React + TypeScript + Vite

This template provides a minimal setup to get React working in Vite with HMR and some Oxlint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the Oxlint configuration

If you are developing a production application, we recommend enabling type-aware lint rules by installing `tsrs` and editing `.oxlintrc.json`:

```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["react", "typescript", "oxc"],
  "options": {
    "typeAware": true
  },
  "rules": {
    "react/rules-of-hooks": "error",
    "react/only-export-components": ["warn", { "allowConstantExport": true }]
  }
}
```

See the [Oxlint rules documentation](https://oxc.rs/docs/guide/usage/linter/rules) for the full list of rules and categories.
