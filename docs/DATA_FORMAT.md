# 데이터 형식과 FE/BE 연결

파일명과 데이터의 용도는 최종 제출 제안서를 따릅니다. 카탈로그 데이터 규격은 팀에서 합의했습니다. 나머지 영역의 협의 중인 계약은 기존 문구를 유지합니다. 담당자는 기능별로 필요한 규격을 확인하고 합의를 기록한 뒤 그 기능의 개발을 시작합니다. 합의 이력은 [결정 기록](DECISIONS.md)에서 확인합니다.

## 저장 파일과 공통 타입

| 파일 | 소유 | UTF-8 JSON 최상위 값 |
| --- | --- | --- |
| `data/content/ingredients.json` | BE1 | `list[Ingredient]` |
| `data/content/rules.json` | BE1 | `list[Rule]` |
| `data/save/my_products.json` | BE2 | `UserState`. 앱이 생성하는 로컬 데이터입니다. |

타입 이름은 문서에서 딕셔너리의 모양을 설명하는 이름입니다. `str`은 문자열, `list[T]`는 T 값의 목록, `T 또는 None`은 값이 아직 없을 수 있다는 뜻입니다. Python의 `None`은 JSON에서 `null`입니다. 다음 표의 키는 모두 필수이며, 선택 사항은 마지막 열에 적었습니다.

| 타입 | 필수 키와 값 | 선택 키 |
| --- | --- | --- |
| `Ingredient` | `id: str`, `name: str`, `category: str`, `preferred_times: list[TimeNote]`, `skin_fit: dict[str, FitNote]` (피부 타입 값이 키) | `aliases: list[str]` |
| `TimeNote` | `time: str` (`am` 또는 `pm`), `source: str` | `conditions: str` |
| `FitNote` | `status: str` (`recommended`, `unsuitable`, `neutral`), `reason: str`, `source: str` | — |
| `Rule` | `pair: list[str]` (성분 ID 두 개), `level: str` (`conflict` 또는 `caution`), `reason: str`, `fix: str`, `source: str` | — |
| `ProductInput` | `name: str`, `category: str` (아래 공통 제품 종류 값), `ingredient_ids: list[str]` | — |
| `Product` | `ProductInput`의 키와 `id: str` | — |
| `UserState` | `skin_type: str 또는 None`, `products: list[Product]` | — |
| `Catalog` | `ingredients: list[Ingredient]`, `rules: list[Rule]` | — |

피부 타입 값은 `dry`(건성), `oily`(지성), `combination`(복합성), `dehydrated_oily`(수부지), `sensitive`(민감성)입니다. `None`은 초기 미선택 상태입니다. 카탈로그 성분 ID와 규칙의 성분 ID 참조에는 아래의 검증 기준을 적용합니다. 그 밖의 문자열은 기존대로 앞뒤 공백 제거 후 유효성 및 필수값을 확인하고, 주요 성분은 최소 한 개를 선택하는 것을 제안합니다. 성분 ID 및 제품 ID는 각각 고유합니다. 성분 선택 중복과 순서만 뒤집힌 조합 규칙의 중복은 오류로 처리합니다. 제품명은 식별에 사용하지 않으므로 동명이면 목록에서 ID로 구분한다는 초안입니다.

`Rule.source`, `FitNote.source`, `TimeNote.source`에는 원문을 찾을 수 있는 문서명과 URL 또는 DOI, 필요한 경우 관련 절과 적용 조건을 기록합니다. BE1이 근거를 확인하고 PR 리뷰어가 원문과 대조합니다. 제안서의 화면 예시와 아래 가상 데이터는 실제 규칙에 반영하지 않습니다. 피부 타입 정보 누락은 `unknown`, 확인된 권장 시간대가 없으면 빈 목록으로 표현합니다.

### 카탈로그 데이터 검증 · 팀 합의

- `ingredients.json`과 `rules.json`은 UTF-8 JSON 배열입니다. 성분 배열은 한 개 이상이어야 하며, 규칙 배열은 `[]`일 수 있습니다. JSON 객체 키 중복 및 비표준 숫자 값 `NaN`, `Infinity`, `-Infinity`는 오류입니다.
- 성분, 규칙, 중첩된 시간대 및 피부 타입 판정에는 위 타입별 필수·선택 필드와 자료형, 허용값을 적용합니다. 미정의 필드와 공백으로만 구성된 필수 문자열은 오류입니다. 피부 타입 근거가 없는 키는 생략하며 `skin_fit: {}`도 정상입니다. 권장 시간대 근거가 없으면 `preferred_times: []`를 사용합니다.
- 성분 ID는 영문 소문자와 숫자로 이루어진 단어를 하이픈으로 연결하는 kebab-case(`[a-z0-9]+(?:-[a-z0-9]+)*`)로 씁니다. 성분 ID와 규칙의 성분 ID 참조는 입력값 그대로 검증합니다. 앞뒤 공백, 형식 위반 및 성분 ID 중복은 오류이며 ID 자동 보정이나 정규화는 하지 않습니다.
- `name`에는 한글 대표명을 기록합니다. 선택 필드 `aliases`에는 검증된 영문명과 동일 성분의 별칭을 기록할 수 있습니다. `category`는 기존 문자열 필드를 사용합니다.
- 규칙의 `pair`에는 카탈로그에 존재하는 서로 다른 성분 ID 두 개가 필요합니다. 같은 성분을 두 번 참조하거나 이미 등록한 쌍을 같은 순서 또는 역순으로 다시 쓰면 오류입니다.
- 오류 계약은 아래 함수 호출 계약을 따릅니다. 손상 JSON과 데이터 검증 오류는 `ValueError`, 카탈로그 파일 누락과 읽기 실패는 `OSError` 계열입니다.

## 반환 데이터

다음 키도 모두 필수입니다. 목록이 비면 `[]`를 반환하고 단일 결과가 없으면 지정된 곳에서 `None`을 반환합니다.

| 타입 | 키와 값 |
| --- | --- |
| `Match` | `product_ids: list[str]` (두 개), `rule: Rule` |
| `PairResult` | `matches: list[Match]`, `unruled_pairs: list[list[str]]` (일치 규칙이 0개인 제품쌍), `unknown_combinations: list[UnknownCombination]` (일치 규칙이 없는 개별 성분 조합) |
| `UnknownCombination` | `product_ids: list[str]` (제품 ID 두 개), `ingredient_ids: list[str]` (같은 순서에 대응하는 성분 ID 두 개) |
| `ProductFit` | `product_id: str`, `status: str` (`unsuitable`, `no_flag`, `unknown`), `reasons: list[str]`. 하나라도 부적합하면 `unsuitable`, 그렇지 않고 하나라도 적합 정보가 없으면 `unknown`입니다. `no_flag`는 확인된 자료에서 부적합 판정이 없다는 뜻입니다. |
| `SkinResult` | `product_fits: list[ProductFit]`, `recommended_ids: list[str]` (보유 제품에 없는 권장 성분 ID) |
| `AnalysisResult` | `pairs: PairResult`, `skin: SkinResult` |
| `RoutineSlot` | `days: list[str]` (`mon`부터 `sun`), `time: str` (`am`, `pm`), `product_ids: list[str]` (사용 순서대로) |
| `RoutineResult` | `slots: list[RoutineSlot]`, `unplaced_ids: list[str]`, `notes: list[str]` |
| `Placement` | `days: list[str]`, `time: str`, `step: int` (1부터 시작) |
| `SimulationResult` | `candidate: Product` (임시 ID), `pairs: PairResult` (후보와 관련된 행만), `skin_fit: ProductFit`, `placements: list[Placement]`, `summary: str` (`review_required`, `conditional`, `insufficient_data`), `notes: list[str]` |

제품쌍별로 두 제품에서 각각 성분을 하나씩 뽑아 모든 조합을 확인합니다. 일부만 일치하면 `matches`와 나머지 `unknown_combinations`을 함께 반환합니다. 전부 미등록이면 제품쌍을 `unruled_pairs`에, 개별 조합을 `unknown_combinations`에 기록합니다. 제품이 하나뿐이면 둘 다 비어 있습니다. 표에는 확인된 판정과 정보 부족을 함께 표시합니다. 규칙 일치 건수나 빈 표를 안전 판정에 사용하지 않습니다.

## 루틴 처리 기준 · 팀 협의용 초안

| 항목 | 기술적 처리와 팀 협의 사항 |
| --- | --- |
| 제품 종류 | `toner`(토너), `serum`(세럼), `cream`(크림), `mask`(마스크), `other`(기타)를 후보로 두고 두 입력 탭에서 같은 읽기 전용 선택 목록을 사용합니다. |
| 사용 순서 | 근거를 검토하고 합의한 종류별 순서표를 적용합니다. 순서가 미정이거나 같으면 제품 ID로 표시 순서를 고정하고, 근거 부족을 표시합니다. |
| 시간대 | 출처의 적용 조건에 맞는 값만 후보로 사용합니다. 확인된 시간대가 여러 성분에 있으면 교집합을 구합니다. 근거가 없는 성분은 정보 부족으로 기록합니다. 제품 전체에 시간대 근거가 없거나 교집합이 비면 미배치로 표시하는 안입니다. |
| 복수 규칙 | 해당 판정과 근거를 모두 유지하고 검토를 마친 배치 제약을 함께 적용합니다. 주의를 배치 제약으로 반영할 조건과 우선순위는 팀이 합의합니다. 자유 서술 `fix`에서 제약을 자동 추론하지 않습니다. |
| 미배치 | 유효 슬롯이 없으면 `unplaced_ids`에 제품을 넣고 `notes`에 이유를 기록합니다. |
| 빈도·요일 | 출처와 적용 조건을 확인한 빈도·간격에 따라 요일을 고릅니다. 근거가 부족하면 매일 사용이나 임의 횟수를 가정하지 않고 요일 근거 부족을 표시합니다. |
| 재현성 | 요일 월~일, 시간대 아침→저녁, 합의한 종류 순위, 제품 ID 순으로 후보를 선택하고 출력합니다. 순서표와 빈도·간격·배치 제약을 나타낼 데이터 키는 근거 확인 뒤 합의합니다. |

## 함수 호출 계약

FE와 BE는 같은 Python 프로세스에서 딕셔너리와 리스트를 전달합니다. BE 함수는 호출자의 데이터를 변경하지 않습니다. 분석과 미리보기에는 파일 쓰기가 없습니다.

모든 함수의 반환 타입은 성공 기준입니다. 기본 경로는 저장소 기준으로 모듈에서 해석하며, 선택 매개변수 `content_dir`, `save_path`는 `pathlib.Path 또는 None`입니다. 테스트에서는 임시 폴더 경로를 넘깁니다.

| 모듈 · 담당 | 함수와 매개변수 | 반환과 호출 시점 |
| --- | --- | --- |
| `catalog.py` · BE1 | `load_catalog(content_dir=None)` | `Catalog`. 앱 시작 때 한 번 로드합니다. |
| `analysis.py` · BE1 | `analyze_products(state: UserState, catalog: Catalog)` | `AnalysisResult`. FE2의 분석 버튼과 BE2의 후보 비교에서 호출합니다. 피부 타입이 필요합니다. |
| `routine.py` · BE2 | `build_routine(products: list[Product], analysis: AnalysisResult, catalog: Catalog)` | `RoutineResult`. 분석 직후 FE2와 후보 비교 내부에서 호출합니다. 분석 결과는 같은 제품 목록에서 얻어야 합니다. |
| `simulation.py` · BE2 | `simulate_purchase(state: UserState, candidate: ProductInput, catalog: Catalog)` | `SimulationResult`. FE2의 시뮬레이션 버튼에서 호출합니다. 후보를 임시 ID로 분석하고 해당 후보의 결과만 돌려줍니다. |
| `storage.py` · BE2 | `load_user_state(save_path=None)` | `UserState`. 앱 시작 시 읽습니다. 미생성 파일이면 빈 상태를 반환합니다. |
| `storage.py` · BE2 | `set_skin_type(state: UserState, skin_type: str, save_path=None)` | `UserState`. FE1에서 타입 선택을 저장한 뒤 최신 상태로 교체합니다. |
| `storage.py` · BE2 | `add_product(state: UserState, product: ProductInput, catalog: Catalog, save_path=None)` | `UserState`. FE1 등록 및 FE2 구매 확정 시 새 ID를 부여해 저장한 상태를 반환합니다. |
| `storage.py` · BE2 | `remove_product(state: UserState, product_id: str, save_path=None)` | `UserState`. FE1의 삭제 시 저장한 상태를 반환합니다. |

| 상황 | 계약 | FE 처리 |
| --- | --- | --- |
| 필수 입력 누락, 잘못된 값, 중복 성분, 알 수 없는 ID | `ValueError`. 손상 JSON과 잘못된 파일 구조도 여기에 포함합니다. | 입력이면 해당 입력을 다시 확인하도록 안내합니다. 파일이면 재설정 전에 담당자에게 확인하도록 표시하고 오류 파일을 보존합니다. |
| 카탈로그 파일 누락, 읽기·쓰기 실패 | `OSError` 계열. 사용자 파일 최초 미생성만 정상 초기 상태입니다. | 사용자용 실패 메시지를 표시합니다. 저장 실패 시 기존 상태를 보존하고, 시작 시 데이터 로드가 실패하면 해당 데이터에 의존하는 동작을 막습니다. |
| 정상 빈 상태 | 빈 제품 목록으로 분석하면 빈 충돌·적합성 목록을 반환할 수 있습니다. 루틴은 빈 슬롯과 미배치 목록을 반환합니다. 권장 성분은 선택된 피부 타입의 자료가 있을 때 표시할 수 있습니다. | 보유 제품 없음, 등록된 규칙 없음, 데이터 부족을 맥락에 맞게 표시합니다. |

저장 함수는 이전 파일을 먼저 지우지 않습니다. 새 내용을 같은 폴더의 임시 파일에 기록한 후 교체하는 방법을 권장합니다. 성공 반환 전에는 FE가 보유 목록을 확정하지 않습니다. 후보 입력 또는 사용자 상태 변경 시 FE2가 이전 미리보기를 무효화하고 다시 비교하도록 안내합니다.

## 탭 생성과 사용자 상태 · 팀 협의용 초안

| 파일 · 담당 | 생성 함수 | `actions`에 전달할 BE 함수 |
| --- | --- | --- |
| `vanity_tab.py` · FE1 | `create_vanity_tab(parent, get_state, on_state_saved, catalog, actions)` | `set_skin_type`, `add_product`, `remove_product` |
| `analysis_tab.py` · FE2 | `create_analysis_tab(parent, get_state, on_state_saved, catalog, actions)` | `analyze_products`, `build_routine` |
| `purchase_tab.py` · FE2 | `create_purchase_tab(parent, get_state, on_state_saved, catalog, actions)` | `simulate_purchase`, `add_product` |

`parent`는 `ttk.Notebook`, `get_state() -> UserState`는 현재 상태 조회, `on_state_saved(new_state: UserState) -> None`은 저장 성공 알림입니다. `catalog`는 공통 `Catalog`, `actions`는 BE 함수명을 키로 하고 호출 함수를 값으로 하는 딕셔너리입니다. 생성 함수는 `(frame, refresh)`를 반환합니다. `frame`은 `ttk.Frame`, `refresh() -> None`은 최신 상태를 화면에 반영하는 함수입니다.

`app.py`가 `load_user_state()` 결과와 카탈로그를 보관합니다. 탭은 버튼을 누를 때 `get_state()`로 읽고 직접 수정하지 않습니다. 피부 타입 선택·등록·삭제·구매 확정이 저장에 성공하면 탭은 반환 상태를 `on_state_saved`에 전달합니다. 앱은 변경된 상태로 교체한 뒤 등록한 탭의 `refresh()`를 호출합니다. 내 화장대는 표를 갱신하고 분석·구매 탭은 이전 결과를 무효화합니다. 후보 입력 변경은 구매 탭에서 즉시 미리보기를 무효화합니다. 구매 확정 성공 시 같은 미리보기는 다시 쓸 수 없습니다. 저장 실패 시 콜백을 호출하지 않고 기존 상태와 입력을 유지합니다.

탭은 `app.py`, 다른 탭, 아직 구현되지 않은 BE를 직접 import하지 않습니다. 독립 실행 시 해당 탭만 Notebook에 붙이고 Mock `actions`를 전달합니다. [단일 탭 실행 예시](DEVELOPMENT_GUIDE.md#mock으로-독립-개발하기)

## 호출 예시

아래 코드는 향후 FE 연결 순서를 설명하는 문서 예시입니다.

```python
# 앱 시작과 FE1의 피부 타입 선택 및 등록
catalog = load_catalog()
state = load_user_state()
state = set_skin_type(state, "dry")
draft = {"name": "가상 제품", "category": "serum", "ingredient_ids": ["demo-a"]}
state = add_product(state, draft, catalog)

# FE2 분석하기
analysis = analyze_products(state, catalog)
routine = build_routine(state["products"], analysis, catalog)

# FE2 미리보기와 구매 확정은 별도 버튼에서 실행
candidate = {"name": "가상 후보", "category": "cream", "ingredient_ids": ["demo-b"]}
preview = simulate_purchase(state, candidate, catalog)
# 유효한 미리보기를 보면서 구매 확정을 누른 경우에만 호출
state = add_product(state, candidate, catalog)
```

## Mock으로 먼저 화면 만들기

아래 값은 문서에서만 사용하는 가상 예시입니다. FE는 작업 중 함수 자리에 같은 형태의 고정 반환값을 연결하고, 실제 BE가 준비되면 호출을 교체합니다. Mock에서 저장 실패는 `OSError`, 입력 오류는 `ValueError`를 발생시키면 됩니다.

```python
mock_catalog = {
    "ingredients": [
        {"id": "demo-a", "name": "가상 성분 A", "category": "예시",
         "preferred_times": [{"time": "am", "source": "Mock 전용"}],
         "skin_fit": {"dry": {"status": "neutral", "reason": "화면 확인용",
                              "source": "Mock 전용"}}},
        {"id": "demo-b", "name": "가상 성분 B", "category": "예시",
         "preferred_times": [], "skin_fit": {}},
    ],
    "rules": [],
}
mock_state = {
    "skin_type": "dry",
    "products": [
        {"id": "p1", "name": "가상 제품", "category": "serum",
         "ingredient_ids": ["demo-a"]},
    ],
}
mock_analysis = {
    "pairs": {"matches": [], "unruled_pairs": [], "unknown_combinations": []},
    "skin": {
        "product_fits": [{"product_id": "p1", "status": "no_flag", "reasons": []}],
        "recommended_ids": [],
    },
}
mock_routine = {
    "slots": [],
    "unplaced_ids": ["p1"],
    "notes": ["가상 제품의 요일 배치 근거가 부족합니다."],
}
mock_preview = {
    "candidate": {"id": "preview-b", "name": "가상 후보", "category": "cream",
                  "ingredient_ids": ["demo-b"]},
    "pairs": {"matches": [], "unruled_pairs": [["p1", "preview-b"]],
              "unknown_combinations": [{"product_ids": ["p1", "preview-b"],
                                        "ingredient_ids": ["demo-a", "demo-b"]}]},
    "skin_fit": {"product_id": "preview-b", "status": "unknown", "reasons": []},
    "placements": [],
    "summary": "insufficient_data",
    "notes": ["판단에 필요한 등록 정보가 부족합니다."],
}
```

표 렌더링용 가상 `Match`를 추가하면 해당 제품쌍을 `unruled_pairs`에서 빼고, 일치한 성분 조합만 `unknown_combinations`에서 뺍니다. 후보에 가상 성분을 하나 더 넣고 그 조합을 `unknown_combinations`에 남기면 일부 규칙만 등록된 화면을 확인할 수 있습니다.

## 계약 변경

변경 이유, 이전·새 호출 예시, 저장 JSON 영향 및 담당 파일을 Issue에 적습니다. 호출하는 FE, 데이터를 제공하는 BE, 의존하는 BE가 함께 확인합니다. 합의한 문서, 구현, Mock을 PR에서 함께 검토하며 기존 사용자 JSON이 영향을 받으면 읽기 호환과 복구 방법도 확인합니다.
