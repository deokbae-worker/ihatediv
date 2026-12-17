import type { ProjectForm } from '../services/api';
import { PACKAGE_MANAGERS, STACK_GROUPS } from '../services/projectForm';

const inputClass = 'w-full px-3 py-2 border-2 border-crt-line bg-screen text-crt-fg focus:border-crt-fg';

interface NewProjectFieldsProps {
  value: ProjectForm;
  onChange: (next: ProjectForm) => void;
  /** 목록에 없는 스택 (쉼표로 구분, 제출할 때 stack에 합친다) */
  extraStack: string;
  onExtraStackChange: (next: string) => void;
  /** existing: 처음 보는 기존 저장소의 첫 이슈와 함께, create: 프로젝트 탭에서 저장소를 새로 만들 때 */
  mode?: 'existing' | 'create';
}

/** 프로젝트 설정 양식 (처음 보는 저장소의 첫 이슈, 프로젝트 탭). 이 값으로 그 저장소의 AGENTS.md를 만든다 */
export function NewProjectFields({ value, onChange, extraStack, onExtraStackChange, mode = 'existing' }: NewProjectFieldsProps) {
  const set = <K extends keyof ProjectForm>(key: K, v: ProjectForm[K]) => onChange({ ...value, [key]: v });
  const toggle = (name: string) =>
    set('stack', value.stack.includes(name) ? value.stack.filter(s => s !== name) : [...value.stack, name]);

  return (
    <fieldset className="space-y-4 border-2 border-crt-line p-3">
      <legend className="px-1 text-sm text-crt-fg">프로젝트 설정</legend>
      {/* 프로젝트 탭은 설명 없이 바로 칸을 보여 준다(대표 결정). 이슈 탭에서 처음 보는 저장소일 때만 무엇이 먼저 진행되는지 알린다 */}
      {mode === 'existing' && (
        <p id="new-project-help" className="text-xs text-crt-dim leading-relaxed">
          처음 보는 저장소입니다. 아래 내용으로 이 저장소의 AGENTS.md를 만들고 프로젝트 문서 작성(규칙 문답 → 전체 작업 계획 → 기본 문서)을 먼저 진행한 뒤, 이 이슈를 자동으로 시작합니다. 저장소에 AGENTS.md가 이미 있으면 그 파일을 그대로 씁니다.
        </p>
      )}

      <div>
        <label htmlFor="project-overview" className="block text-sm text-crt-dim mb-1">서비스 개요</label>
        <textarea
          id="project-overview"
          rows={2}
          value={value.overview}
          onChange={e => set('overview', e.target.value)}
          className={inputClass}
          placeholder="예: 옛 비디오 대여점 스타일의 영화 OTT 서비스"
        />
      </div>

      {STACK_GROUPS.map(group => (
        <fieldset key={group.label}>
          <legend className="text-sm text-crt-dim mb-1">{group.label}</legend>
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            {group.options.map(name => (
              <label key={name} className="flex items-center gap-2 min-h-[32px] text-sm cursor-pointer">
                <input
                  type="checkbox"
                  checked={value.stack.includes(name)}
                  onChange={() => toggle(name)}
                  className="w-4 h-4 accent-[var(--crt-fg)]"
                />
                {name}
              </label>
            ))}
          </div>
        </fieldset>
      ))}

      <div>
        <label htmlFor="project-extra-stack" className="block text-sm text-crt-dim mb-1">기타 스택 (쉼표로 구분)</label>
        <input
          id="project-extra-stack"
          type="text"
          value={extraStack}
          onChange={e => onExtraStackChange(e.target.value)}
          className={inputClass}
          placeholder="예: Three.js, GSAP"
        />
      </div>

      <fieldset>
        <legend className="text-sm text-crt-dim mb-1">패키지 매니저</legend>
        <div className="flex gap-4">
          {PACKAGE_MANAGERS.map(pm => (
            <label key={pm} className="flex items-center gap-2 min-h-[32px] text-sm cursor-pointer">
              <input
                type="radio"
                name="project-package-manager"
                checked={value.package_manager === pm}
                onChange={() => set('package_manager', pm)}
                className="w-4 h-4 accent-[var(--crt-fg)]"
              />
              {pm}
            </label>
          ))}
        </div>
      </fieldset>

      <div>
        <label htmlFor="project-features" className="block text-sm text-crt-dim mb-1">주요 기능 (한 줄에 하나)</label>
        <textarea
          id="project-features"
          rows={3}
          value={value.features}
          onChange={e => set('features', e.target.value)}
          className={inputClass}
          placeholder={'예: 작품 탐색\n검색'}
        />
      </div>

      <div>
        <label htmlFor="project-design-refs" className="block text-sm text-crt-dim mb-1">디자인 레퍼런스 (한 줄에 하나, 주소나 설명)</label>
        <textarea
          id="project-design-refs"
          rows={2}
          value={value.design_refs}
          onChange={e => set('design_refs', e.target.value)}
          className={inputClass}
          placeholder="예: https://example.com"
        />
      </div>

      <div>
        <label htmlFor="project-apis" className="block text-sm text-crt-dim mb-1">외부 API (한 줄에 하나, 이름과 문서 주소)</label>
        <textarea
          id="project-apis"
          rows={2}
          value={value.apis}
          onChange={e => set('apis', e.target.value)}
          aria-describedby="project-apis-hint"
          className={inputClass}
          placeholder="예: TMDB https://developer.themoviedb.org"
        />
        {/* 양식 값은 공개 저장소의 이슈·AGENTS.md에 남으므로 키는 받지 않는다 (서버도 키처럼 보이는 값을 지운다) */}
        <p id="project-apis-hint" className="mt-1 text-xs text-crt-dim">
          API 키는 적지 마세요. 코드는 환경변수로 읽고, 실제 키는 배포처나 GitHub Secrets에 직접 넣습니다.
        </p>
      </div>
    </fieldset>
  );
}
