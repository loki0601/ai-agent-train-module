# 문제 1 코드 리뷰

## 확인 결과 요약

| 구분 | 판정 | 근거 |
|---|---|---|
| 범위 준수 | 통과 | `git diff --stat baseline-1` 기준 승인된 바꿀 파일 3개(`catalog/views.py`, `catalog/models.py`, `templates/catalog/product_list.html`)만 수정됨. 테스트(`catalog/tests/`)·검증 도구(`harness/`)·업무 문서(`docs/`)·시드·타 화면 파일은 변경 없음 (`[범위] 통과 — baseline-1 뒤 바꿀 파일 3개 중 3개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`). |
| 기능 보존 | 통과 | 「영향 범위」 표의 기능 7개(R1~R7 및 상품 상세 별점 폴백) 모두 유지됨. `Subquery` 분리 집계로 조인 행 뻥튀기 없이 영업 매장 재고(R4)와 숨김 제외 리뷰 합·개수(R5)를 계산하며, `Decimal` + `ROUND_HALF_UP` 반올림 및 `None → 0 / 품절 / 리뷰 없음` 처리, `Prefetch(..., order_by("name"))`(R3), 상품 상세의 미주석(unannotated) 폴백(`catalog/models.py:65-79`)이 정상 동작함 (`[회귀 테스트] 7개 중 7개 통과`, `[화면] 표 해시 4곳 중 4곳 같음`). |
| 요청 완료 | 통과 | 상품 수와 무관하게 상수 쿼리(전체 3개, 종류 필터 4개)로 목록을 조회하며(`[재현 테스트] 1개 중 1개 통과`), 제약 1(페이지 분할 금지)과 제약 2(화면 결과 캐싱 금지 — 매 요청 DB 직접 조회로 R7 보장)를 모두 준수함. |

## 필수 수정

없음

## 참고

| 위치 | 설명 |
|---|---|
| `catalog/models.py:54-55` | `ingredient_names`는 `_prefetched_objects_cache`에 `ingredients`가 있으면 `self.ingredients.all()` 순서를 그대로 사용한다. 현재 `catalog/views.py:42`에서는 `Prefetch("ingredients", queryset=Ingredient.objects.order_by("name"))`로 정렬해 넘기므로 문제가 없지만, 추후 다른 뷰에서 정렬 없는 일반 `prefetch_related("ingredients")`를 사용하면 R3의 가나다순 보장이 깨질 수 있다(필요 시 `sorted(i.name for i in self.ingredients.all())`로 방어 가능). |
