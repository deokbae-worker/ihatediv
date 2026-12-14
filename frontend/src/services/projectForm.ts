import type { ProjectForm } from './api';

// 기술 스택 체크박스 묶음 (서버는 고른 이름으로 역할·검사 명령·배포처를 정한다)
export const STACK_GROUPS: { label: string; options: string[] }[] = [
  { label: '프레임워크', options: ['React', 'Next.js', 'Vue', 'Nuxt', 'SvelteKit', 'Astro'] },
  { label: '언어', options: ['TypeScript'] },
  { label: '스타일', options: ['Tailwind CSS', 'Sass', 'CSS Modules'] },
  { label: '상태·데이터', options: ['Zustand', 'Pinia', 'TanStack Query'] },
  { label: '백엔드', options: ['FastAPI', 'Express', 'Supabase'] },
  { label: '테스트', options: ['Vitest', 'Playwright'] },
  { label: '배포', options: ['Vercel', 'Netlify', 'Cloudflare Pages', 'GitHub Pages'] }
];

export const PACKAGE_MANAGERS: ProjectForm['package_manager'][] = ['npm', 'pnpm', 'yarn'];

export const EMPTY_PROJECT: ProjectForm = {
  overview: '',
  stack: ['TypeScript', 'Vitest', 'Playwright'],
  package_manager: 'npm',
  features: '',
  design_refs: ''
};
