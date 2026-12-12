// 화면에 보여 줄 저장소 이름: 계정 이름(deokbae-worker/)은 모두 같으므로 뺀다
export const displayRepo = (repo: string) => repo.replace(/^deokbae-worker\//, '');

// 이슈를 가리키는 이름: "저장소#번호" (예: ihatediv#91). 저장소가 달라도 번호가 겹치지 않게 한다
export const issueRef = (repo: string, id: number) => `${displayRepo(repo)}#${id}`;
