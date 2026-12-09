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
| `Rule` | `pair: list[str]` (성분 ID 두 개), `level: str` (`conflict` 또는 `caution`), `reason: str`, `fix: str`, `source: str` | `conditions: str` (`caution` 전용, 공백 제거 후 비어 있으면 오류) |
| `ProductInput` | `name: str`, `category: str` (아래 공통 제품 종류 값), `ingredient_ids: list[str]` | — |
| `Product` | `ProductInput`의 키와 `id: str` | — |
| `UserState` | `skin_type: str 또는 None`, `products: list[Product]` | — |
| `Catalog` | `ingredients: list[Ingredient]`, `rules: list[Rule]` | — |

피부 타입 값은 `dry`(건성), `oily`(지성), `combination`(복합성), `dehydrated_oily`(수부지), `sensitive`(민감성)입니다. `None`은 초기 미선택 상태입니다. 카탈로그 성분 ID와 규칙의 성분 ID 참조에는 아래의 검증 기준을 적용합니다. 그 밖의 문자열은 기존대로 앞뒤 공백 제거 후 유효성 및 필수값을 확인하고, 주요 성분은 최소 한 개를 선택하는 것을 제안합니다. 성분 ID 및 제품 ID는 각각 고유합니다. 성분 선택 중복과 순서만 뒤집힌 조합 규칙의 중복은 오류로 처리합니다. 같은 이름의 제품도 등록할 수 있습니다. 식별은 제품 ID로 하고, 화면에서 동명 제품은 `이름 (ID)`로 구분합니다.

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

### 분석 입력과 반환 · DEC-003

- 제품 ID는 고유해야 합니다. 각 제품은 카탈로그에 등록된 성분 ID를 한 개 이상 포함해야 합니다. 빈 성분 목록, 동일 제품 내 중복 성분 ID, 미등록 성분 ID, 허용되지 않은 피부 타입은 `ValueError`입니다. 빈 보유 제품 목록은 정상 입력입니다.
- `skin_type=None`이면 제품 수와 관계없이 궁합 분석을 수행하고 `skin.product_fits`와 `skin.recommended_ids`는 `[]`를 반환합니다. 피부 타입이 선택된 경우 제품 0개면 궁합 결과와 제품 적합성 목록이 비고 권장 성분을 반환합니다. 제품 1개면 궁합 결과가 비고 해당 제품의 적합성과 미보유 권장 성분을 반환합니다. 2개 이상이면 제품 간 궁합도 비교합니다.
- 서로 다른 제품쌍을 한 번씩 비교하고 제품별 성분 목록의 모든 조합을 확인합니다. 동일 제품쌍에서 같은 `Rule`이 여러 번 일치하면 `matches`에 한 번만 넣습니다. 다른 제품쌍의 동일 규칙과 한 제품쌍의 서로 다른 규칙은 모두 유지합니다.
- 일부 규칙이 일치해도 미등록 성분 조합을 `unknown_combinations`에 유지합니다. 각 성분 ID는 같은 위치의 제품 ID에 대응하며, 성분 구성이 같아도 대응이 다르면 합치지 않습니다. 서로 다른 제품의 동일 성분 조합도 여기에 기록하며, 그 자체로 충돌이나 주의를 부여하지 않습니다. `unruled_pairs`에는 일치 규칙이 0개인 제품쌍을 한 번씩 넣습니다. `matches`는 규칙 단위이고 `unknown_combinations`는 개별 조합 단위이므로 두 목록의 길이 합은 전체 비교 조합 수와 다를 수 있습니다.
- `ProductFit.reasons`는 `성분명: 판정 이유` 형식의 `list[str]`입니다. 부적합 이유와 정보 부족 이유를 모두 담되 부적합을 먼저 반환하며, 각 종류 안에서는 제품 내 성분 등록 순서를 따릅니다. 두 이유가 모두 있으면 상태는 `unsuitable`입니다. `no_flag`이면 `reasons=[]`입니다. 사유 문자열은 화면 안내용이며 FE2나 BE2가 새 판정이나 배치 제약을 계산하는 데 파싱하지 않습니다.
- `recommended_ids`에는 선택한 피부 타입에서 `recommended`이고 어느 보유 제품에도 들어 있지 않은 성분 ID를 중복 없이 반환합니다. 조합 규칙 기반 필터나 점수는 적용하지 않습니다. 권장은 병용 안전성이나 구매 적합성을 보장하지 않습니다. 분석은 호출자의 `state`와 `catalog`를 변경하지 않으며 파일 쓰기나 네트워크 요청을 하지 않습니다.
- `matches`는 `conflict` → `caution` → 제품 ID 쌍 → 규칙 성분 ID 쌍 순서로 정렬합니다. 각 쌍의 비교 키는 방향에 무관하도록 두 ID를 사전순으로 정렬하며, 반환하는 `Rule.pair`와 제품·성분 ID의 대응은 보존합니다. `unruled_pairs`와 `unknown_combinations`는 보유 제품 및 성분 목록의 탐색 순서, `product_fits`는 보유 제품 순서, `recommended_ids`는 카탈로그 성분 순서로 반환합니다. 이 순서는 루틴 배치 우선순위에 적용하지 않습니다.
- 표에는 확인된 판정과 정보 부족을 함께 표시합니다. 규칙 일치 건수나 빈 표를 안전 판정에 사용하지 않습니다.

## 루틴 처리 기준 · DEC-004

- `conditions`가 있는 `caution`은 제품쌍 매트릭스와 상세 결과에 조건 확인형 주의로 표시합니다. `Match.rule`은 해당 필드를 보존합니다. 현재 입력은 농도, 제형, 사용 시작 시점, 피부 상태를 확인할 수 없으므로 이 항목은 시간대 분리, 미배치, 요일 지정에 적용하지 않습니다.

| 항목 | 합의한 동작 |
| --- | --- |
| 제품 종류와 표시 순서 | 두 입력 탭은 `toner`(토너), `serum`(세럼), `cream`(크림), `mask`(마스크), `other`(기타)를 공통 읽기 전용 목록으로 사용합니다. 이 순서를 기본 표시 순서로 적용하고, 같은 종류는 기존 제품 ID 순으로 표시합니다. 종류 순서 자체에는 사용 순서를 뒷받침하는 근거가 없습니다. |
| 시간대 근거 | 출처의 적용 조건이 맞는 권장 시간대만 후보로 사용합니다. 근거가 있는 성분들의 시간대 교집합을 적용하고, 근거가 없는 성분은 정보 부족으로 안내합니다. 교집합이 비면 이유를 기록하고 미배치합니다. 충돌을 피하기 위해 확인된 권장 시간대를 벗어나지 않습니다. |
| 기본 배치 | 적용 가능한 시간대 근거가 전혀 없는 제품은 아침과 저녁을 모두 기본 배치 대상으로 표시합니다. 상위 제약을 적용한 뒤 남은 시간대에 배치하고 «기본 배치(시간대 근거 없음)»로 안내합니다. 두 시간대 표시는 하루 두 번 사용 권장이 아닙니다. |
| 충돌·주의 | 충돌 제품은 같은 시간대를 공유할 수 없습니다. 근거 범위 내에서 분리할 수 없으면 미배치 사유를 남깁니다. 주의는 규칙의 근거와 적용 조건이 시간대 분리를 뒷받침할 때 가능한 범위에서 분리합니다. 분리할 수 없어 같은 시간대에 남거나 다른 종류의 주의가 있으면 해당 조합의 안내를 표시합니다. 자유 서술 `fix`에서 배치 제약을 자동 추론하지 않습니다. |
| 배치 우선순위 | 충돌 분리 → 성분 시간대 근거 → 주의 분리 → 기본 배치. 유효 슬롯이 없으면 `unplaced_ids`와 `notes`로 제품과 이유를 반환합니다. 기본 배치와 주의 안내는 기존 `notes`에서 전달합니다. |
| 요일·빈도 | 검토된 근거가 있을 때 해당 조건으로 요일을 표시합니다. 근거가 없으면 `days: []`로 반환하며 «요일 구분 없음 · 사용 빈도는 제품 안내를 따르세요»와 함께 시간대 및 순서만 표시합니다. 빈 배열에서 매일 사용이나 사용 횟수를 추론하지 않습니다. |

### 주간 일정 초안

- `build_weekly_routine(products, analysis, catalog, preferences=None)`는 분석 탭의 선택적 주간 조회입니다. `slots`는 하루·시간대별 기존 `RoutineSlot` 구조를 사용하며 `excluded`, `alternatives`, `problems` (제품 ID별 사유), `unknown_time`을 함께 반환합니다. 기존 `build_routine()`과 구매 반환 계약은 유지합니다.
- 설정은 제품 ID별 선택 필드 `included` (기본 true), `time` (am/pm, 생략 시 자동), `days` (고유한 mon–sun), `weekly_count` (정수 1–7)입니다. 요일만 지정하면 해당 요일을 요청하고, 횟수도 지정하면 선택 요일을 후보로 씁니다. 시간대만 설정하면 기본 초안 빈도를 유지합니다. 하루에 제품별 한 번까지 배치합니다.
- 설정은 보유 목록 파일과 같은 디렉터리의 별도 `my_products.routine.json`에 저장합니다. 파일 없음은 기본값, 읽기 실패는 기본 초안을 표시하며, 쓰기 실패 시 기존 파일과 표시 계획을 유지합니다. 현재 목록에 없는 제품 설정은 적용하지 않습니다.
- 요일·횟수는 사용자 설정 또는 편의를 위한 초안입니다. 권장 시간대 근거·충돌을 지키고 부적합 제품은 별도 안내합니다. 일반 주의는 배치 선호에만 사용하고 조건 확인형 주의는 안내에만 사용합니다. 기본 초안은 레티노이드·각질 제거 제품을 군별로 가능한 한 분산하며, 한 주를 반복할 때의 일요일과 월요일 간격도 고려합니다. 보습 크림은 제약이 허용하는 범위에서 저녁을 우선합니다. 이는 일정 초안의 선호 기준이며 사용 횟수나 최소 간격의 근거가 아닙니다. 다른 제품은 유형 내에서 교대로 제안하고, 달성되지 않은 명시적 요청은 이유를 표시합니다.

## 구매 시뮬레이션 기준 · DEC-005

- 종합 판정에서 주의로 집계하는 것은 `conditions`가 없는 기존 `caution`입니다. 조건 확인형 규칙도 후보의 `pairs.matches`에 남고, 화면에서 개수와 조건을 별도로 표시합니다. 이 규칙만 있는 경우 종합 판정은 `insufficient_data`이며 확인창 및 구매 확정 계약은 유지됩니다.

- 후보 관련 `pairs.matches`에 `conflict`가 있거나 후보의 `skin_fit.status`가 `unsuitable`이면 `review_required`입니다. 그 외에 `conditions` 없는 후보 관련 `caution`이 있으면 `conditional`, 나머지는 `insufficient_data`입니다. 안전이나 구매 가능을 뜻하는 판정값은 두지 않습니다.
- 확인된 판정을 우선하되, 미등록 조합·피부 적합성 정보 부족·루틴 위치 미확인 등은 종합 판정과 별도로 표시합니다. 기존 보유 제품끼리의 판정은 분석 결과와 구분해 안내하며 후보의 종합 판정이나 `SimulationResult.pairs`에 포함하지 않습니다.
- 피부 타입 미선택 시 FE2는 내 화장대의 피부 타입 선택을 안내하며 시뮬레이션을 호출하지 않습니다. 직접 호출 시 `ValueError`입니다.
- 현재 입력과 사용자 상태에 유효한 미리보기라면 세 판정 모두 구매 확정을 허용합니다. `review_required`에서만 추가 확인창을 열고, 취소하면 저장을 호출하지 않습니다.

## 참고 안내

- `data/content/guidance.json`은 `ingredients.json`, `rules.json`과 별도로 검증합니다. `load_guidance(catalog, content_dir=None)`은 안내 배열을 읽고, `find_guidance(state, guidance, *, candidate=None)`는 `{entry, product_ids}` 목록을 반환합니다. 기존 공개 함수의 반환 키와 저장 형식은 유지됩니다.
- 안내는 고유 `id`, `kind` (`conditional_caution`, `complement`, `skin_care`, `usage`), `scope`, `ingredient_ids`, `title`, `condition`, `message`, `evidence_type` (`professional_guidance`, `expert_consensus`, `formulation_trial`, `review`), `sources` (제목과 HTTPS URL을 가진 객체 목록)를 가집니다.
- 대상은 `between_products` (서로 다른 제품의 성분쌍), `within_product` (같은 제품의 성분쌍), `ingredient` (하나 이상 일치), `skin_type` (성분 ID 없이 선택 타입만 적용)입니다. 선택 필드 `skin_type`은 지정된 타입에만 노출합니다. 후보 조회는 후보 자체와 후보–보유 관계만 계산하며, 타입 전용 안내는 별도 맥락으로 포함합니다.
- `covered_by_rule: true`는 동일 성분쌍의 조건 확인형 규칙과 내용이 겹치는 안내를 기록용으로 보존합니다. 조회에서 생략해 한 번만 표시합니다. 나머지 동일 메시지는 화면에 한 건으로 묶고 관련 제품을 합칩니다. 안내 파일 오류 시 앱은 참고 안내 오류를 표시하고 기존 기능을 계속 제공합니다.

## 함수 호출 계약

FE와 BE는 같은 Python 프로세스에서 딕셔너리와 리스트를 전달합니다. BE 함수는 호출자의 데이터를 변경하지 않습니다. 분석과 미리보기에는 파일 쓰기가 없습니다.

모든 함수의 반환 타입은 성공 기준입니다. 기본 경로는 저장소 기준으로 모듈에서 해석하며, 선택 매개변수 `content_dir`, `save_path`는 `pathlib.Path 또는 None`입니다. 테스트에서는 임시 폴더 경로를 넘깁니다.

| 모듈 · 담당 | 함수와 매개변수 | 반환과 호출 시점 |
| --- | --- | --- |
| `catalog.py` · BE1 | `load_catalog(content_dir=None)` | `Catalog`. 앱 시작 때 한 번 로드합니다. |
| `analysis.py` · BE1 | `analyze_products(state: UserState, catalog: Catalog)` | `AnalysisResult`. FE2의 분석 버튼과 BE2의 후보 비교에서 호출합니다. `skin_type=None`이면 궁합만 분석합니다. 구매 미리보기의 피부 타입 사전 조건은 유지됩니다. |
| `routine.py` · BE2 | `build_routine(products: list[Product], analysis: AnalysisResult, catalog: Catalog)` | `RoutineResult`. 기본 시간대 배치 및 주간 조회가 없는 탭의 대체 경로에 사용합니다. 분석 결과는 같은 제품 목록에서 얻어야 합니다. |
| `simulation.py` · BE2 | `simulate_purchase(state: UserState, candidate: ProductInput, catalog: Catalog)` | `SimulationResult`. FE2의 시뮬레이션 버튼에서 호출합니다. 후보를 임시 ID로 분석하고 해당 후보의 결과만 돌려줍니다. |
| `storage.py` · BE2 | `load_user_state(save_path=None)` | `UserState`. 앱 시작 시 읽습니다. 미생성 파일이면 빈 상태를 반환합니다. |
| `storage.py` · BE2 | `set_skin_type(state: UserState, skin_type: str, save_path=None)` | `UserState`. FE1에서 타입 선택을 저장한 뒤 최신 상태로 교체합니다. |
| `storage.py` · BE2 | `add_product(state: UserState, product: ProductInput, catalog: Catalog, save_path=None)` | `UserState`. FE1 등록 및 FE2 구매 확정 시 새 ID를 부여해 저장한 상태를 반환합니다. |
| `storage.py` · BE2 | `remove_product(state: UserState, product_id: str, save_path=None)` | `UserState`. FE1의 삭제 시 저장한 상태를 반환합니다. |

| 상황 | 계약 | FE 처리 |
| --- | --- | --- |
| 필수 입력 누락, 잘못된 값, 중복 성분, 알 수 없는 ID | `ValueError`. 손상 JSON과 잘못된 파일 구조도 여기에 포함합니다. | 입력이면 해당 입력을 다시 확인하도록 안내합니다. 파일이면 재설정 전에 담당자에게 확인하도록 표시하고 오류 파일을 보존합니다. |
| 카탈로그 파일 누락, 읽기·쓰기 실패 | `OSError` 계열. 사용자 파일 최초 미생성만 정상 초기 상태입니다. | 사용자용 실패 메시지를 표시합니다. 저장 실패 시 기존 상태를 보존하고, 시작 시 데이터 로드가 실패하면 해당 데이터에 의존하는 동작을 막습니다. |
| 정상 빈 상태 | 빈 제품 목록의 궁합 결과와 제품 적합성 목록은 비어 있습니다. 피부 타입을 선택했으면 해당 타입의 권장 성분을 반환합니다. 루틴은 빈 슬롯과 미배치 목록을 반환합니다. | 보유 제품 없음, 등록된 규칙 없음, 데이터 부족을 맥락에 맞게 표시합니다. |

저장 함수는 이전 파일을 먼저 지우지 않습니다. 새 내용을 같은 폴더의 임시 파일에 기록한 후 교체하는 방법을 권장합니다. 성공 반환 전에는 FE가 보유 목록을 확정하지 않습니다. 후보 입력 또는 사용자 상태 변경 시 FE2가 이전 미리보기를 무효화하고 다시 비교하도록 안내합니다.

## 탭 생성과 사용자 상태 · 팀 협의용 초안

| 파일 · 담당 | 생성 함수 | `actions`에 전달할 BE 함수 |
| --- | --- | --- |
| `vanity_tab.py` · FE1 | `create_vanity_tab(parent, get_state, on_state_saved, catalog, actions)` | `set_skin_type`, `add_product`, `remove_product` |
| `analysis_tab.py` · FE2 | `create_analysis_tab(parent, get_state, on_state_saved, catalog, actions)` | `analyze_products`, `build_routine` |
| `purchase_tab.py` · FE2 | `create_purchase_tab(parent, get_state, on_state_saved, catalog, actions)` | `simulate_purchase`, `add_product` |

`parent`는 `ttk.Notebook`, `get_state() -> UserState`는 현재 상태 조회, `on_state_saved(new_state: UserState) -> None`은 저장 성공 알림입니다. `catalog`는 공통 `Catalog`, `actions`는 BE 함수명을 키로 하고 호출 함수를 값으로 하는 딕셔너리입니다. 생성 함수는 `(frame, refresh)`를 반환합니다. `frame`은 `ttk.Frame`, `refresh() -> None`은 최신 상태를 화면에 반영하는 함수입니다.

`app.py`가 `load_user_state()` 결과와 카탈로그를 보관합니다. 탭은 버튼을 누를 때 `get_state()`로 읽고 직접 수정하지 않습니다. 피부 타입 선택·등록·삭제·구매 확정이 저장에 성공하면 탭은 반환 상태를 `on_state_saved`에 전달합니다. 앱은 변경된 상태로 교체한 뒤 등록한 탭의 `refresh()`를 호출합니다. 내 화장대는 표를 갱신하고 분석·구매 탭은 이전 결과를 무효화합니다. 후보 입력 변경은 구매 탭에서 즉시 미리보기를 무효화합니다. 구매 확정 중 중복 입력을 막고, 성공하면 FE2가 `on_state_saved(new_state)`를 한 번 호출합니다. 앱이 등록된 모든 탭을 갱신하며 사용한 미리보기는 무효화됩니다. `add_product()`의 입력 오류는 `ValueError`, 저장 실패는 `OSError`로 구분합니다. 실패 시 기존 상태·저장 파일·입력을 보존하고 콜백을 호출하지 않습니다. 입력과 상태가 그대로인 저장 실패는 재시도할 수 있습니다.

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
if state["skin_type"] is not None:
    routine = build_routine(state["products"], analysis, catalog)

# FE2 미리보기와 구매 확정은 별도 버튼에서 실행
candidate = {"name": "가상 후보", "category": "cream", "ingredient_ids": ["demo-b"]}
preview = simulate_purchase(state, candidate, catalog)
# 유효한 미리보기의 구매 확정을 누르고, review_required라면 추가 확인을 마친 뒤 호출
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
    "skin_fit": {"product_id": "preview-b", "status": "unknown",
                 "reasons": ["가상 성분 B: 건성 판단 정보 부족"]},
    "placements": [],
    "summary": "insufficient_data",
    "notes": ["판단에 필요한 등록 정보가 부족합니다."],
}
```

표 렌더링용 가상 `Match`를 추가하면 해당 제품쌍을 `unruled_pairs`에서 빼고, 일치한 성분 조합만 `unknown_combinations`에서 뺍니다. 후보에 가상 성분을 하나 더 넣고 그 조합을 `unknown_combinations`에 남기면 일부 규칙만 등록된 화면을 확인할 수 있습니다.

### 분석 계약 확인용 Mock · DEC-003

다음 가상 입력과 기대값은 팀 합의 및 테스트 전용입니다. 기존 단일 탭 실행 예시와 별도로 사용합니다.

```python
def demo_ingredient(suffix, status=None, reason="테스트 전용 근거"):
    return {
        "id": f"demo-{suffix}", "name": f"테스트 전용 {suffix.upper()}",
        "category": "예시", "preferred_times": [],
        "skin_fit": {} if status is None else {
            "dry": {"status": status, "reason": reason, "source": "Mock 전용"}
        },
    }

demo_rule = {
    "pair": ["demo-b", "demo-a"], "level": "conflict",
    "reason": "테스트 전용 충돌", "fix": "테스트 전용 안내", "source": "Mock 전용",
}
demo_catalog = {
    "ingredients": [
        demo_ingredient("a", "recommended"),
        demo_ingredient("b", "unsuitable", "가상 부적합 근거"),
        demo_ingredient("c"),
        demo_ingredient("e", "neutral"),
        demo_ingredient("f", "recommended"),
    ],
    "rules": [demo_rule],
}
demo_state = {
    "skin_type": "dry",
    "products": [
        {"id": "p1", "name": "가상 제품 1", "category": "serum",
         "ingredient_ids": ["demo-a", "demo-b", "demo-c"]},
        {"id": "p2", "name": "가상 제품 2", "category": "serum",
         "ingredient_ids": ["demo-b", "demo-a"]},
        {"id": "p3", "name": "가상 제품 3", "category": "cream",
         "ingredient_ids": ["demo-e"]},
    ],
}
demo_expected = {
    "pairs": {
        "matches": [{"product_ids": ["p1", "p2"], "rule": demo_rule}],
        "unruled_pairs": [["p1", "p3"], ["p2", "p3"]],
        "unknown_combinations": [
            {"product_ids": ["p1", "p2"], "ingredient_ids": ["demo-a", "demo-a"]},
            {"product_ids": ["p1", "p2"], "ingredient_ids": ["demo-b", "demo-b"]},
            {"product_ids": ["p1", "p2"], "ingredient_ids": ["demo-c", "demo-b"]},
            {"product_ids": ["p1", "p2"], "ingredient_ids": ["demo-c", "demo-a"]},
            {"product_ids": ["p1", "p3"], "ingredient_ids": ["demo-a", "demo-e"]},
            {"product_ids": ["p1", "p3"], "ingredient_ids": ["demo-b", "demo-e"]},
            {"product_ids": ["p1", "p3"], "ingredient_ids": ["demo-c", "demo-e"]},
            {"product_ids": ["p2", "p3"], "ingredient_ids": ["demo-b", "demo-e"]},
            {"product_ids": ["p2", "p3"], "ingredient_ids": ["demo-a", "demo-e"]},
        ],
    },
    "skin": {
        "product_fits": [
            {"product_id": "p1", "status": "unsuitable",
             "reasons": ["테스트 전용 B: 가상 부적합 근거", "테스트 전용 C: 건성 판단 정보 부족"]},
            {"product_id": "p2", "status": "unsuitable",
             "reasons": ["테스트 전용 B: 가상 부적합 근거"]},
            {"product_id": "p3", "status": "no_flag", "reasons": []},
        ],
        "recommended_ids": ["demo-f"],
    },
}
```

`p1`·`p2`에서 두 방향으로 일치한 같은 규칙은 한 행으로 반환합니다. 동일 성분과 나머지 미등록 조합은 계속 표시합니다. 이미 보유한 권장 성분 `demo-a`는 추천에서 제외됩니다.

| 같은 Mock의 입력 변형 | 기대 동작 |
| --- | --- |
| 건성, 제품 0개 | 궁합의 세 배열과 `product_fits`는 비고 `recommended_ids=["demo-a", "demo-f"]`입니다. |
| 건성, `p1`만 보유 | 궁합의 세 배열은 비고 `p1` 적합성과 `recommended_ids=["demo-f"]`를 반환합니다. |
| `skin_type=None`, 제품 목록 유지 | 궁합은 `demo_expected["pairs"]`와 같고, 피부 결과의 두 배열은 비어 있습니다. |
| 잘못된 피부 타입, 없는 성분 ID, 빈 성분 목록, 제품 내 중복 성분 ID 또는 중복 제품 ID | 각 입력은 `ValueError`입니다. |

## 계약 변경

변경 이유, 이전·새 호출 예시, 저장 JSON 영향 및 담당 파일을 Issue에 적습니다. 호출하는 FE, 데이터를 제공하는 BE, 의존하는 BE가 함께 확인합니다. 합의한 문서, 구현, Mock을 PR에서 함께 검토하며 기존 사용자 JSON이 영향을 받으면 읽기 호환과 복구 방법도 확인합니다.
