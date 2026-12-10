# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

- 참고 문서: `docs/request-2.md`, `docs/rules-2.md`, `notes/problems.md`, `harness/CONTRACT-2.md`
- 분석 기준: 코드 수정 없음 (읽기 전용 분석)

## 1. 요청 흐름 및 분산 코드 추적

다섯 화면의 회원가 계산과 할인율 표시가 4개 파일 5곳에 중복·분산되어 있다:

1. **상품 목록** (`catalog/templatetags/member.py:14-18` ← `templates/catalog/product_list.html:22`)
   - `settings.MEMBER_DISCOUNT_RATES[tier]`를 읽고 10원 미만 버림(`3,910원`).
2. **상품 상세** (`catalog/shop_views.py:14-19` → `templates/catalog/product_detail.html:9`)
   - `settings.MEMBER_DISCOUNT_RATES[tier]`를 별도로 다시 읽고 10원 미만 버림(`3,910원`).
3. **장바구니** (`catalog/shop_views.py:68-70` → `templates/catalog/cart.html`)
   - `0.9`를 하드코딩하고 **반올림(`ROUND_HALF_UP`)**을 적용해 `3,915 → 3,920원`, 합계 `7,840원`으로 업무 규칙 P2(10원 미만 버림)를 위반한다.
4. **주문 생성** (`catalog/shop_views.py:91-92` → `templates/catalog/order_complete.html`)
   - `0.9`를 하드코딩하고 10원 미만 버림(`3,910원`, 합계 `7,820원`). 현재 10%에서는 우연히 맞지만 할인율을 15%로 바꿔도 따라가지 않는다.
5. **헤더 배너** (`templates/partials/header_extra.html:11` ← `catalog/context_processors.py:6-13`)
   - `골드 회원 10% 할인` 문구가 템플릿에 하드코딩되어 할인율 변경 시 따라가지 않는다.

## 2. 측정값과 대조 (`measure-repro.json`)

- 현재 설정(10%, 호두 깜빠뉴 4,350원 × 2): 목록 `3,910원`, 상세 `3,910원`, 장바구니 `3,920원 / 7,840원`, 주문 `7,820원`, 배너 `골드 회원 10% 할인` — 코드 추적 결과와 100% 일치.
- 15% 덮어쓰기 반영 화면: **2/5** (목록·상세만 `settings.MEMBER_DISCOUNT_RATES` 참조, 장바구니·주문·배너는 하드코딩으로 미반영).
- 설정 참조: **2곳** (`catalog/shop_views.py:17`, `catalog/templatetags/member.py:16`), 하드코딩: **3곳** (`catalog/shop_views.py:70`, `catalog/shop_views.py:92`, `templates/partials/header_extra.html:11`).

## 3. 해결 방법 비교

| 항목 | 방법 A (추천): `catalog/pricing.py` 단일 계산 모듈로 통합 | 방법 B: 각 뷰·템플릿마다 `settings.MEMBER_DISCOUNT_RATES` 직접 참조 |
|---|---|---|
| 설정 참조 수 | **1곳** (`catalog/pricing.py`) — G2 충족 | 4곳 이상 — 제약 1·G2 위반 |
| 규칙 일관성 | `discount_rate`, `member_price`, `banner_text` 한 곳에서 관리 | 10원 미만 버림 규칙이 여러 곳에 중복됨(제약 2 위반) |
| 바꿀 파일 | 5개 (`catalog/pricing.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`, `templates/partials/header_extra.html`) | 4개이나 G2(설정 참조 1곳) 불충족 |

→ **방법 A 추천**: `catalog/pricing.py`에 할인율 조회(`discount_rate`), 회원가 계산(`member_price`), 배너 문구(`banner_text`)를 모아 `MEMBER_DISCOUNT_RATES` 참조를 단 1곳으로 단일화하고, 4개 호출부가 이 모듈만 사용하도록 정리한다.

## 4. 수정 범위 및 영향 분석

- **바꿀 파일**: `catalog/pricing.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- **건드리지 않을 파일**: `bakery/settings.py` (제약 3: 실제 설정값 미변경), `catalog/views.py`, `catalog/models.py`, `templates/catalog/product_list.html`, `reservations/`, `docs/`, `harness/*.py`
- **함께 영향받는 화면**: `templates/partials/header_extra.html`과 `catalog/context_processors.py`는 `templates/base.html`을 상속하는 모든 화면(홈·목록·상세·장바구니·주문·예약)의 헤더 배너에 영향을 준다.
