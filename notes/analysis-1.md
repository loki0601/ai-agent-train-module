# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

- 참고 문서: `docs/request-1.md`, `docs/rules-1.md`, `notes/problems.md`, `harness/CONTRACT-1.md`
- 분석 기준: 코드 수정 없음 (읽기 전용 분석)

## 1. 요청 흐름 추적 (URL → 뷰 → 템플릿 → 모델)

1. **URL 매핑** (`catalog/urls.py:9`)
   - `products/` → `catalog.views.product_list`
2. **뷰** (`catalog/views.py:27-40`)
   - `Product.objects.filter(is_active=True).order_by("category__display_order", "name")` (29줄) — `select_related`, `prefetch_related`, `annotate` 없음.
   - `?category=<slug>`가 있으면 `get_object_or_404(Category, slug=slug)`로 선택 카테고리 조회(33줄, 고정 +1쿼리).
   - `category_nav()`로 상단 종류 탭별 판매 중 상품 수 집계(37줄, 고정 1쿼리).
3. **템플릿** (`templates/catalog/product_list.html:17-28`)
   - `{{ products|length }}`(5줄)에서 상품 목록 쿼리 1회 실행(고정 1쿼리).
   - `{% for product in products %}` 루프 안에서 상품 1개마다 아래 5회 쿼리 발생:
     - `product.category.name` (20줄) → FK 지연 로딩 **1회**
     - `product.ingredient_names` (23줄) → `catalog/models.py:54` `self.ingredients.order_by("name")` **1회**
     - `product.stock_total` (24줄) → `catalog/models.py:62` `self.stocks.filter(store__is_open=True).aggregate(total=Sum("quantity"))` **1회**
     - `product.rating_summary` (27줄) → `class="{% if product.rating_summary == '리뷰 없음' %}..."`와 본문 `{{ product.rating_summary }}`에서 **2회** 호출 → `catalog/models.py:68` `self.reviews.filter(is_hidden=False).aggregate(...)` **2회**

## 2. 측정값과 계산식 대조

- 고정 쿼리: 전체 목록 **2개**(목록 1 + 탭 1), 종류 필터 **3개**(카테고리 1 + 목록 1 + 탭 1)
- 상품당 쿼리: **5개**(종류 1 + 재료 1 + 재고 1 + 별점 2)

| 화면 | 계산식 | 계산값 | 실측값 (`measure-repro.json`) | 일치 여부 |
|---|---|---:|---:|---|
| 케이크 (`?category=cake`, 20개) | `3 + 20 × 5` | 103 | 103 | 일치 |
| 식빵·하드빵 (`?category=bread`, 120개) | `3 + 120 × 5` | 603 | 603 | 일치 |
| 전체 (`/products/`, 600개) | `2 + 600 × 5` | 3,002 | 3,002 | 일치 |

## 3. 해결 방법 비교

| 항목 | 방법 A (추천): ORM 일괄 조회 + 모델 프로퍼티 폴백 + 템플릿 `with` | 방법 B: 뷰 전용 DTO 딕셔너리 직접 조립 |
|---|---|---|
| 핵심 방식 | `product_list`에서 `select_related("category")`, `Prefetch("ingredients", queryset=Ingredient.objects.order_by("name"))`, `Subquery` 기반 `annotate`(영업 매장 재고 합계, 숨김 제외 리뷰 합·개수) 적용. 모델 프로퍼티는 미리 읽은 값이 있으면 사용하고 없으면 기존 쿼리로 폴백. 템플릿 27줄에 `{% with rating=product.rating_summary %}` 적용 | 뷰에서 `Stock`·`Review`·`Ingredient`를 별도 집계해 dict 리스트를 만들고, 템플릿을 모델 프로퍼티 대신 dict 키로 전면 수정 |
| 예상 쿼리 수 | 전체 3개 / 종류 필터 4개 (상품 수와 무관, G1 ≤ 8 충족) | 전체 5~6개 / 종류 필터 6~7개 |
| 제약 1·2 준수 | 페이지 분할 없음, 캐싱 없음 (R7 충족) | 페이지 분할 없음, 캐싱 없음 |
| 바꿀 파일 수 | **3개** (`catalog/views.py`, `catalog/models.py`, `templates/catalog/product_list.html`) | 2개이나 업무 규칙 계산 로직이 모델·뷰에 이중화됨 |
| 위험 요소 | `stocks`와 `reviews`를 단순 `annotate(Sum)`으로 동시 조인하면 카테시안 곱 중복 합산 위험 → 반드시 `Subquery`로 분리 집계 | 규칙(R3~R5) 변경 시 모델과 뷰 양쪽을 고쳐야 함 |

→ **방법 A 추천**: 업무 규칙 계산을 모델 한 곳에 유지하면서 쿼리 수를 상수(3~4개)로 줄이고, `product_detail` 등 다른 호출부의 호환성을 폴백으로 안전하게 지킬 수 있다.

## 4. 수정 범위 및 영향 분석

### 바꿀 파일
- `catalog/views.py` — `product_list` 쿼리셋에 `select_related` · `Prefetch` · `Subquery` 기반 `annotate` 추가
- `catalog/models.py` — `Product.ingredient_names` · `stock_total` · `rating_summary`가 프리페치/어노테이션 값을 우선 사용하고 없으면 기존 쿼리로 폴백하도록 수정
- `templates/catalog/product_list.html` — 27줄 `product.rating_summary` 중복 호출을 `{% with %}`로 정리

### 건드리지 않을 파일
- `catalog/shop_views.py`, `templates/catalog/product_detail.html` (다른 화면 — 폴백으로 기존 동작 유지)
- `catalog/pricing.py`, `reservations/` (요청 2·3 범위)
- `docs/`, `harness/*.py`, `catalog/seeding.py`, `bakery/diagnostics.py` (보호 대상)

### 함께 영향받는 화면 (호출부 검색 결과)
- `templates/catalog/product_detail.html:21`: `{{ product.rating_summary }}` 호출 → `catalog/models.py:66` `Product.rating_summary`를 수정하면 **상품 상세 화면의 리뷰 평균 별점·리뷰 수 표시**도 영향을 받는다.
- `notes/keep-1.md` 점검: 현재 `notes/keep-1.md`에는 예시 1건(재고 0 → 품절)만 적혀 있으며, R1~R7 및 상품 상세 별점(새 기능)은 아직 빠져 있으므로 3단계 테스트 작성 전 체크리스트에 추가가 필요하다.
