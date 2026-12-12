// 화면에 보여 줄 저장소 이름: 계정 이름(deokbae-worker/)은 모두 같으므로 뺀다
export const displayRepo = (repo: string) => repo.replace(/^deokbae-worker\//, '');
