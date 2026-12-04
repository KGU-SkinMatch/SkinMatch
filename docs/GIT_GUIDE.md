# GitHub 협업 가이드

Git과 IDE 설치·로그인은 LMS의 「Antigravity IDE 개발환경 설정 가이드」를 따라 준비합니다. 초대받은 GitHub 계정으로 로그인해 초대 알림을 열고 수락합니다. [SkinMatch 저장소](https://github.com/KGU-SkinMatch/SkinMatch)에서 Issues와 Pull requests를 확인합니다. 이 팀은 `main`과 기능별 작업 브랜치로 협업합니다. 브랜치 보호 설정 여부와 관계없이 작업은 기능 브랜치에서, `main` 반영은 리뷰된 PR에서 진행합니다.

## 처음 나오는 용어

| 용어 | 의미 |
| --- | --- |
| Repository | 코드, 문서, 변경 이력을 보관하는 저장소 |
| Clone | GitHub의 저장소를 내 PC에 복제하는 작업 |
| Branch | 다른 작업과 분리해 변경 이력을 이어가는 작업 공간 |
| main | 팀이 통합한 기준 브랜치 |
| Commit | 선택한 파일의 변경을 메시지와 함께 이력에 남기는 작업 |
| Push | 로컬 브랜치 이력을 GitHub에 올리는 작업 |
| Pull | 원격 이력을 받아 현재 로컬 브랜치에 반영하는 작업 |
| Issue | 담당자, 작업 범위와 완료 조건을 기록하는 작업표 |
| Pull Request (PR) | 작업 브랜치의 변경을 리뷰하고 합치자고 요청하는 글 |
| Review | 변경과 테스트를 읽고 승인하거나 수정을 요청하는 과정 |
| Merge | 브랜치의 변경 이력을 기준 브랜치에 합치는 작업 |
| Conflict | Git이 같은 부분의 두 변경을 자동으로 합치지 못한 상태 |

## 초대부터 작업 브랜치까지

1. GitHub에서 **Issues → New issue**로 이동해 기능·버그 템플릿을 선택합니다. 같은 작업이 이미 있으면 그 Issue를 사용합니다. Issue를 열고 오른쪽 **Assignees**에서 팀원의 GitHub 사용자 이름을 검색해 선택합니다. 목록에 없다면 초대 수락 여부와 지정 권한을 확인합니다. 담당 역할과 기능 ID, 파일 범위, 완료 기준은 본문에도 남깁니다. [GitHub의 담당자 지정 안내](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/assigning-issues-and-pull-requests-to-other-github-users)
2. 처음 한 번, 프로젝트를 둘 **상위 폴더**의 터미널에서 아래 Clone 명령을 실행합니다. IDE에서 **폴더 열기**로 생성된 SkinMatch 폴더를 열고 **터미널 → 새 터미널**을 선택합니다. 이후 명령은 이 저장소 루트의 IDE 터미널에 한 줄씩 입력합니다.
3. 아래 표의 순서로 원격과 상태를 확인하고 로컬 `main`을 업데이트한 뒤 새 이름을 사용해 작업 브랜치를 만듭니다.

| 터미널 명령 | 무엇을 하는지와 실행 전 확인 | 정상 결과 / 오류 시 확인 |
| --- | --- | --- |
| `git clone https://github.com/KGU-SkinMatch/SkinMatch.git` | 상위 폴더에서 저장소를 내려받습니다. URL, 폴더 생성 가능 여부를 확인합니다. | SkinMatch 폴더가 생깁니다. 기존 폴더가 있으면 이미 Clone했는지 확인합니다. 인증 오류는 초대를 수락한 계정과 네트워크를 확인합니다. |
| `git remote -v` | 루트에서 연결된 원격 주소를 확인합니다. | `origin`에 SkinMatch 주소가 fetch/push용으로 보입니다. 비어 있으면 열린 폴더와 Clone 상태를 확인합니다. |
| `git status --short --branch` | 브랜치와 수정·스테이지·미추적 파일을 확인합니다. 브랜치를 바꾸거나 Pull하기 직전에 반복합니다. | 첫 줄이 현재 브랜치이고, 작업 변경이 없으면 뒤에 파일 목록이 없습니다. 파일이 보이면 현재 브랜치의 변경을 먼저 정리합니다. |
| `git switch main` | 위 상태에서 작업 중인 변경을 정리한 뒤 기준 브랜치로 이동합니다. | 현재 브랜치가 `main`입니다. 변경을 덮을 수 있다는 오류가 나면 원래 작업 브랜치의 변경부터 확인합니다. |
| `git pull --ff-only origin main` | `main`에 있고 정리된 상태에서 최신 이력을 받아옵니다. | 최신 상태 또는 빠른 전진 업데이트가 표시됩니다. 이력이 갈라졌으면 현재 커밋과 원격을 팀원과 확인합니다. |
| `git switch -c feature/fe1-vanity` | 최신 `main`에서 Issue에 대응하는 새 브랜치를 만듭니다. | 새 브랜치로 이동합니다. 같은 이름이 있으면 기존 작업인지 확인한 뒤 이름을 정합니다. |

역할별 이름 예시는 `feature/fe1-vanity`, `feature/fe2-analysis`, `feature/be1-rules`, `feature/be2-storage`입니다. 한 Issue에 한 범위를 정하고 브랜치 이름의 마지막 부분은 그 작업을 알아볼 수 있게 붙입니다.

### main에서 작업을 시작한 경우

아직 Commit하지 않았다면 `git status --short --branch`로 확인하고, 현재 위치에서 `git switch -c feature/fe1-vanity`처럼 새 이름의 브랜치를 만듭니다. 변경을 먼저 버리거나 Pull할 필요가 없습니다. 다시 `git status --short --branch`를 실행해 작업 브랜치와 변경 파일이 함께 보이는지 확인합니다.

로컬 `main`에서 이미 Commit했다면 먼저 새 브랜치를 만들어 커밋을 보존한 뒤 작업 브랜치에서 작업을 이어갑니다. `main`을 Push하지 말고, 보존한 브랜치와 로컬 `main` 상태를 팀원과 확인한 다음 로컬 기준 브랜치 복구를 진행합니다. 이미 원격에 올렸다면 팀에 즉시 공유하고 원격 이력을 임의로 덮어쓰지 않습니다.

## 변경 확인, Commit, Push

예시는 FE1의 제품 등록 화면입니다. 파일명과 브랜치명은 실제 작업에 맞춰 바꿉니다.

| 루트 터미널 명령 | 무엇을 하는지와 실행 전 확인 | 정상 결과 / 오류 시 확인 |
| --- | --- | --- |
| `git status --short --branch` | 작업 브랜치에서 바뀐 전체 파일을 확인합니다. | Issue에 예상된 파일이 나옵니다. 모르는 파일이나 개인정보가 있으면 Stage 전에 확인합니다. |
| `git diff -- src/frontend/vanity_tab.py` | 기존 추적 파일의 스테이지 전 변경 줄을 읽습니다. 새 미추적 파일은 IDE에서 전체 내용을 엽니다. | 수정 줄이 나옵니다. 출력이 없으면 경로와 추적·스테이지 상태를 확인합니다. |
| `git add -- src/frontend/vanity_tab.py` | 검토한 파일 하나를 Stage합니다. 저장 데이터 및 인증 정보가 없는지 확인합니다. | 보통 별도 출력이 없습니다. 경로 오류나 ignore 안내가 나오면 파일 위치와 제외 규칙을 확인합니다. |
| `git diff --cached` | 다음 Commit에 들어갈 변경 줄을 확인합니다. | 필요한 파일과 줄만 보입니다. 다른 파일이 보이면 Commit 전에 Stage 목록을 수정합니다. |
| `git commit -m "feat: 내 화장대 제품 등록 화면 추가"` | 현재 브랜치와 Stage 내용을 확인하고 변경 기록을 생성합니다. | 커밋 ID와 메시지가 나옵니다. 작성자 설정이나 추가할 파일이 없다는 오류는 LMS 설정과 상태를 확인합니다. |
| `git push -u origin feature/fe1-vanity` | 현재 작업 브랜치 이름을 확인한 후 원격에 게시합니다. | GitHub에 브랜치가 생깁니다. 제공된 PR 링크 또는 저장소에서 확인합니다. 인증·권한·브랜치 이름과 원격 갱신 거절 메시지를 점검합니다. |

파일을 확인하고 필요한 경로만 Stage합니다. 예를 들어 `git restore --staged -- src/frontend/vanity_tab.py`는 파일을 다음 커밋 목록에서 빼며 작업 중인 파일 내용은 보존합니다. 루트에서 `git status --short --branch`로 경로를 확인한 뒤 실행합니다. `git diff --cached`에서 해당 파일이 빠졌는지 확인하고, 오류가 나면 경로와 Stage 상태를 다시 확인합니다. 민감한 파일을 실수로 Stage했다면 그 경로에 같은 방법을 적용합니다.

### 커밋 메시지

`종류: 무엇을 바꿨는지` 한 줄로 작성합니다. `feat`는 기능 추가, `fix`는 오류 수정, `docs`는 문서, `test`는 테스트, `refactor`는 동작을 유지한 내부 구조 변경, `chore`는 설정·유지보수입니다.

| 역할 | 예시 |
| --- | --- |
| FE1 | `feat: 내 화장대 제품 등록 화면 추가` |
| FE2 | `fix: 후보 입력 변경 시 미리보기 초기화` |
| BE1 | `test: 제품쌍의 부분 규칙 등록 사례 검증` |
| BE2 | `feat: 구매 확정 후 사용자 목록 저장` |

## PR, 리뷰, Merge

1. GitHub **Pull requests → New pull request**를 엽니다. `base`는 변경을 받을 브랜치(`main`), `compare`는 변경을 가져올 작업 브랜치입니다. 비교 화면에서 대상 파일을 확인한 뒤 제목·테스트·관련 Issue를 적고 **Create pull request**를 누릅니다. 병합 시 해당 Issue를 닫으려면 `Closes #번호`를 사용합니다. [GitHub의 PR 생성 안내](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request)
2. 작성자는 PR 오른쪽 **Reviewers**에서 관련 팀원을 선택합니다. 리뷰어는 **Files changed → Review changes**에서 변경과 테스트를 확인하고 **Approve** 또는 **Request changes**를 선택한 뒤 **Submit review**를 누릅니다. 작성자는 같은 브랜치에 수정 사항을 올리고 리뷰어에게 재검토를 요청합니다. [GitHub의 리뷰 안내](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews)
3. 팀 리뷰 및 테스트가 끝나고 미해결 수정 요청이 없으면 병합 권한이 있는 팀원이 PR에서 **Merge pull request → Confirm merge**를 실행합니다. **Merged** 상태와 연결된 Issue를 확인합니다.
4. 로컬에서 `git status --short --branch`로 변경이 없는지 확인한 뒤 `git switch main`, `git pull --ff-only origin main`을 차례로 실행합니다. 통합 흐름을 확인한 후 다음 Issue용 브랜치를 만듭니다.

## 작업 브랜치에 최신 main 반영

IDE의 저장소 루트에서 `git status --short --branch`로 현재 브랜치가 기능 브랜치이고 진행 중인 변경이 정리됐는지 확인합니다. `git fetch origin`으로 원격 최신 이력을 받습니다. 인증·네트워크 오류가 없으면 같은 브랜치에서 `git merge origin/main`을 실행합니다. 이미 최신이면 `Already up to date`가 나오며, 새 변경이 들어오면 업데이트 또는 병합 결과가 표시됩니다.

충돌이 나면 `git status`에 표시된 파일을 담당자와 합의해 수정하고, 테스트한 뒤 경로별로 Stage합니다. `git status`에서 충돌이 모두 해결됐는지 확인하고 `git merge --continue`로 병합을 마칩니다. 시작 전에 작업 트리가 깨끗했고 진행 중인 병합을 취소해야 한다면 `git merge --abort`로 병합 전 상태로 돌아갑니다. 이후 시작한 충돌 해결 내용이 필요하면 취소 전에 따로 보관합니다.

## 충돌 또는 위험한 명령

충돌이 나면 현재 변경과 들어오는 변경을 IDE에서 비교하고 같은 줄을 수정한 담당자와 필요한 결과를 정합니다. 충돌 표식을 제거한 합의본을 실행하고 필요한 파일만 Stage한 뒤 Git 상태에 표시되는 절차와 팀의 리뷰를 따릅니다. 작업 중 변경을 어떻게 보존할지 모르겠으면 파일을 덮어쓰기 전에 팀에 현재 브랜치와 오류를 공유합니다.

- `git push --force`는 원격 이력을 덮어쓸 수 있습니다.
- `git reset --hard`는 로컬 변경을 잃을 수 있습니다.
- `git clean -fd`는 미추적 파일과 폴더를 삭제합니다.

위 세 명령은 초보자가 문제 해결을 위해 임의로 실행하지 않습니다.
