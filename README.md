# SkinMatch

![Python](https://img.shields.io/badge/Python-3776AB) ![tkinter](https://img.shields.io/badge/GUI-tkinter-356688) ![JSON](https://img.shields.io/badge/Storage-JSON-555555)

SkinMatch는 보유 화장품의 주요 성분을 바탕으로 조합을 살피고, 피부 타입에 맞춘 사용 루틴과 구매 전 비교를 제공하는 데스크톱 앱입니다. 경기대학교 심화프로그래밍 4인 팀 프로젝트입니다.

제품별 성분을 따로 검색하는 번거로움을 줄이는 것이 목적입니다. 성분 조회에 그치지 않고 내 제품 목록을 기준으로 충돌 이유, 시간대·요일별 사용 순서, 새 제품을 넣었을 때의 변화를 한 흐름에서 보여주는 것이 차별점입니다.

## 처음 참여한다면

1. 이 README에서 목표와 자신의 역할을 확인합니다.
2. [PRD](docs/PRD.md)에서 기능 범위와 완료 조건을 확인합니다.
3. [기능 명세](docs/FUNCTIONAL_SPECIFICATION.md)에서 담당 기능 ID와 테스트 사례를 찾습니다.
4. [데이터 형식](docs/DATA_FORMAT.md)과 [화면 명세](docs/UI_SPEC.md)에서 상대 담당자와 맞출 입력·출력을 확인합니다.
5. [개발 가이드](docs/DEVELOPMENT_GUIDE.md), [Git 가이드](docs/GIT_GUIDE.md), [AI 작업 규칙](AGENTS.md)을 읽고 Issue에 담당 범위와 파일을 적습니다. 최신 `main`에서 기능 브랜치를 만든 뒤 AI 구현 계획을 검토합니다.

| 역할 | 담당 | 첫 작업 예시 |
| --- | --- | --- |
| FE1 | 메인 창, 피부 타입 선택, 등록·삭제 | `FR-01` Issue에서 `app.py`, `vanity_tab.py`의 범위를 나누고 가상 성분·저장 결과로 내 화장대를 확인합니다. |
| FE2 | 분석 결과, 루틴표, 구매 시뮬레이션 | `FR-02`·`FR-03` 중 하나의 Issue를 잡고 해당 탭에서 Mock 결과와 빈 상태를 표시합니다. |
| BE1 | 성분 데이터, 충돌·피부 타입 적합성 분석 | `FR-02` Issue에서 데이터 형식과 출처 검토 기준을 확인하고 FE2·BE2에 반환값을 공유합니다. |
| BE2 | 루틴, 구매 후보 비교, 저장·불러오기 | `FR-01` 저장부터 작업 단위를 나누고 FE1·FE2·BE1과 해당 함수 계약을 확인합니다. |

## 핵심 기능과 완료 기준

- [ ] `FR-01` **내 화장대**에서 피부 타입 선택, 제품 등록·삭제, 재실행 후 복원이 됩니다.
- [ ] `FR-02` **분석 결과**에서 충돌·주의와 근거, 피부 타입별 적합성·보완 성분, 아침·저녁 주간 초안을 볼 수 있습니다.
- [ ] `FR-03` **구매 시뮬레이션**에서 후보 비교, 루틴 위치 확인, 구매 확정 후 보유 목록 반영이 됩니다.
- [ ] 오프라인에서 세 탭을 연결해 정상·빈 입력·저장 오류를 검증합니다.

분석 결과는 등록된 출처와 입력한 주요 성분을 바탕으로 제공하는 참고 정보입니다. 실제 농도·제형·사용량·개인별 피부 반응에 따라 결과가 달라질 수 있습니다.

## 기술과 데이터 흐름

| 기술 | 용도 |
| --- | --- |
| Python | 앱과 분석 로직 |
| tkinter | 데스크톱 창, 입력 요소, 탭, 결과표 |
| json | UTF-8 데이터 읽기와 저장 |
| itertools | 제품 두 개씩 비교할 조합 구성 |
| difflib | 성분명 유사 검색을 선택 구현할 때 사용 |
| Git / GitHub | 변경 이력, Issue, PR 및 리뷰 |

```text
내 화장대 → 사용자 상태 저장·복원
분석 결과 → 성분·조합 규칙 조회 → 충돌 및 적합성 분석 → 루틴 생성 → 결과 표시
구매 후보 → 임시 비교 → 결과 표시 → 구매 확정 → 보유 목록 저장
```

| 데이터 파일 | 내용 |
| --- | --- |
| `data/content/ingredients.json` | 성분 분류, 권장 시간대, 피부 타입별 적합 정보 |
| `data/content/rules.json` | 성분 조합 판정, 이유, 해결 방법, 검증 가능한 출처 |
| `data/content/guidance.json` | 조건별 보습·피부 관리·사용법 참고 안내와 출처 |
| `data/save/my_products.json` | 이 PC의 피부 타입 및 보유 제품 목록. Git 제외 대상입니다. |
| `data/save/my_products.routine.json` | 선택한 제품별 주간 일정 설정. Git 제외 대상입니다. |

## 저장소 구조

프로젝트 초기 구조입니다. 아래에 최종 버전의 주요 실행 파일과 테스트를 이어서 정리했습니다.

```text
SkinMatch/
├── src/
│   ├── __init__.py
│   ├── backend/__init__.py
│   └── frontend/__init__.py
├── data/
│   ├── content/.gitkeep
│   └── save/.gitkeep
├── tests/.gitkeep
├── docs/
│   ├── PRD.md
│   ├── FUNCTIONAL_SPECIFICATION.md
│   ├── DATA_FORMAT.md
│   ├── UI_SPEC.md
│   ├── DEVELOPMENT_GUIDE.md
│   └── GIT_GUIDE.md
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── feature.md
│   │   └── bug.md
│   └── pull_request_template.md
├── AGENTS.md
├── .gitignore
└── README.md
```

최종 버전의 주요 파일입니다. 역할별 수정 범위와 공통 파일 협의 방법은 [개발 가이드](docs/DEVELOPMENT_GUIDE.md)를 따릅니다.

```text
src/
├── frontend/
│   ├── app.py                    # FE1 · 실행과 공통 상태
│   ├── vanity_tab.py             # FE1
│   ├── analysis_tab.py           # FE2
│   └── purchase_tab.py           # FE2
└── backend/
    ├── catalog.py                # BE1
    ├── analysis.py               # BE1
    ├── routine.py                # BE2
    ├── simulation.py             # BE2
    └── storage.py                # BE2
data/
├── content/{ingredients,rules}.json  # BE1
└── save/my_products.json            # 앱이 PC에 생성
tests/
├── test_analysis.py              # BE1
├── test_routine.py               # BE2
├── test_simulation.py           # BE2
└── test_storage.py              # BE2
```

## 실행과 개발 일정

Python과 `tkinter`가 필요합니다. Python 3.14.3과 Tk 8.6.15의 Windows 환경에서 검증했습니다. 별도 Python 패키지 설치 없이 저장소 루트에서 실행할 수 있습니다.

```powershell
python -m src.frontend.app
```

`tkinter` 설치를 확인하려면 `python -m tkinter`를 실행합니다. 테스트는 저장소 루트에서 다음 명령으로 실행합니다.

```powershell
python -B -m unittest discover -s tests -v
```

앱은 저장소에 포함된 카탈로그를 불러오고 인터넷 연결 없이 동작합니다. 저장에 성공하면 피부 타입과 보유 제품 목록을 `data/save/my_products.json`에 기록하고 다음 실행에서 불러옵니다.

**분석 결과 → 분석하기 → 루틴 보기**에서 주간 일정 초안을 확인할 수 있습니다. 날짜와 빈도는 편집 가능한 초안이며, 구매 화면의 기본 시간대 배치에는 개인 주간 설정이 적용되지 않습니다.

| 기간 | 목표 |
| --- | --- |
| 1주 차 | 계약과 파일 담당 확정, Issue 분리, UI 초안 및 데이터 출처 확인 |
| 2주 차 | 세 핵심 기능 구현과 연동, 저장·재실행 및 오프라인 동작 확인 |
| 남은 기간 | 오류·빈 상태 검증, 통합 수정, 시연과 제출 기록 정리 |

## 협업과 AI 사용

Issue 하나에서 작업 범위를 정하고 최신 `main`으로부터 기능 브랜치를 만듭니다. `main` 반영은 PR과 팀원 리뷰를 거칩니다. 파일 담당과 공통 계약 변경은 관련 팀원과 Issue에서 합의합니다.

초기 저장소 문서와 폴더 구성에는 **Codex**를 사용했습니다. 개발 과정에서 사용한 AI 도구, 프롬프트와 결과는 실제 수행한 작업을 기준으로 기록합니다.
