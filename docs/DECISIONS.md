# 공통 규격 결정 기록

이 문서는 공통 규격의 합의 이력을 관리합니다. 구현 기준은 병합된 최신 [데이터 형식](DATA_FORMAT.md), [기능 명세](FUNCTIONAL_SPECIFICATION.md), [화면 명세](UI_SPEC.md)입니다.

팀 합의는 2026-12-04에 네 역할의 동의를 받았다는 사용자 보고로 확인했습니다. 실제 합의 일자는 별도로 확인되지 않았습니다. 미결 항목의 참여 역할은 추후 협의 대상입니다.

| ID · 결정 | 상태 · 합의 일자 | 참여 역할 | 결정 내용과 이유 | 적용 범위 · 관련 문서 및 Issue | 추후 확인 사항 |
| --- | --- | --- | --- | --- | --- |
| DEC-001 · 단계별 합의와 착수 | 확정 · 합의 일자 미확인, 2026-12-04 보고 | BE1·BE2·FE1·FE2 | 기능에 필요한 선행 규격부터 합의하고 기록한 뒤 착수합니다. 기능별 의존성을 명확히 해 관련 담당자가 같은 기준으로 개발할 수 있게 합니다. | 공통 규격 합의 및 기능별 착수 · [개발 가이드](DEVELOPMENT_GUIDE.md), [#1](https://github.com/KGU-SkinMatch/SkinMatch/issues/1) | 공통 문서 PR 병합 및 각 기능 Issue의 착수 조건 기록 |
| DEC-002 · 카탈로그 구조와 검증 | 확정 · 합의 일자 미확인, 2026-12-04 보고 | BE1·BE2·FE1·FE2 | 기존 카탈로그 타입과 로더 계약을 유지하고 ID·JSON·규칙 검증을 확정했습니다. 식별·참조 오류를 로드 단계에서 발견하고 Mock과 실제 데이터의 형식을 일치시킵니다. | 카탈로그 성분·규칙·로더 · [데이터 형식](DATA_FORMAT.md), [#1](https://github.com/KGU-SkinMatch/SkinMatch/issues/1), [#2](https://github.com/KGU-SkinMatch/SkinMatch/issues/2) | 병합한 규격 중 카탈로그 범위가 Issue #2 착수 조건에 기록됐는지 확인 |
| DEC-003 · 분석 함수와 결과 반환 | 미결 · — | BE1·BE2·FE2 | 기존 함수·반환 계약을 유지합니다. 화면 설명과 후속 처리에 함께 쓰이는 결과라 세부 사례를 대조합니다. | 분석 계약 · [데이터 형식](DATA_FORMAT.md), [#1](https://github.com/KGU-SkinMatch/SkinMatch/issues/1), [#3](https://github.com/KGU-SkinMatch/SkinMatch/issues/3) | 피부 타입 미선택 호출, 빈 보유 목록 화면, 동일 성분 조합, 중복 제거·정렬, 정보 부족 사유, 제품 전체 판정과 개별 성분 표시 |
| DEC-004 · 루틴 생성과 배치 | 미결 · — | BE2·BE1·FE1·FE2 | 기존 루틴 계약을 유지합니다. 배치와 화면 표시가 같은 조건을 따르도록 정책과 입력 자료를 함께 검토합니다. | 루틴 계약 · [기능 명세](FUNCTIONAL_SPECIFICATION.md), [데이터 형식](DATA_FORMAT.md), [#1](https://github.com/KGU-SkinMatch/SkinMatch/issues/1) | 제품 종류 추가, 기본 배치와 사용 순서, 시간대 근거 부족, 권장과 필수 제한, 복수 규칙 우선순위, 빈도·요일 및 확장 데이터 |
| DEC-005 · 구매 시뮬레이션 | 미결 · — | BE2·BE1·FE2 | 기존 미리보기·확정 계약을 유지합니다. 결과가 구매 가능 여부와 저장에 연결되므로 예외 상태의 기대 동작을 먼저 확인합니다. | 구매 계약 · [기능 명세](FUNCTIONAL_SPECIFICATION.md), [데이터 형식](DATA_FORMAT.md), [#1](https://github.com/KGU-SkinMatch/SkinMatch/issues/1) | 종합 판정 우선순위, 정보 부족 시 확정 여부, 피부 타입 미선택 처리 |
| DEC-006 · 제품 입력·저장과 상태 관리 | 미결 · — | FE1·FE2·BE1·BE2 | 기존 입력·저장·상태 전달 계약을 유지합니다. 저장 자료와 호출부의 호환성을 확인한 뒤 추가 검증을 결정합니다. | 제품 입력·저장·콜백 · [데이터 형식](DATA_FORMAT.md), [화면 명세](UI_SPEC.md), [#1](https://github.com/KGU-SkinMatch/SkinMatch/issues/1) | 제품 ID 및 사용자 입력·저장 데이터의 추가 검증, 저장 실패·콜백·상태 갱신 및 이전 결과 무효화의 연동 사례 |
