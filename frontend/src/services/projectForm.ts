import type { ProjectForm } from './api';

// 기술 스택 체크박스 묶음 (서버는 고른 이름으로 역할·검사 명령·배포처를 정한다).
// 언어는 TypeScript로 고정이라 고르지 않는다(서버가 항상 넣는다). 상태·데이터 라이브러리는 개발하면서 정한다 (2026-12-15 대표 결정)
export const STACK_GROUPS: { label: string; options: string[] }[] = [
  { label: '프레임워크', options: ['React', 'Next.js', 'Vue'] },
  { label: '스타일', options: ['Tailwind CSS', 'Sass', 'vanilla-extract'] },
  // 백엔드를 고르면 AGENTS.md 역할이 풀스택이 되고 ROADMAP에 API·DB 작업이 들어간다 (안 고르면 목 데이터)
  { label: '백엔드', options: ['Next.js Route Handlers', 'Supabase', 'PostgreSQL', 'Prisma'] },
  { label: '테스트', options: ['Vitest', 'Playwright'] },
  { label: '배포', options: ['Vercel', 'Netlify', 'Cloudflare Pages', 'GitHub Pages'] }
];

export const PACKAGE_MANAGERS: ProjectForm['package_manager'][] = ['npm', 'pnpm', 'yarn'];

export const EMPTY_PROJECT: ProjectForm = {
  overview: '',
  stack: ['TypeScript', 'Vitest', 'Playwright'],
  package_manager: 'npm',
  features: '',
  design_refs: '',
  apis: ''
};
