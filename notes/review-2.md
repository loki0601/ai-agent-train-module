# 문제 2 코드 리뷰

## 확인 결과 요약

| 항목 | 결과 | 근거 |
|---|---|---|
| 범위 준수 | 통과 | `baseline-2` 이후 변경 파일이 확정한 5개(`catalog/pricing.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `catalog/context_processors.py`, `templates/partials/header_extra.html`)뿐이며, `bakery/settings.py`·테스트·검증 도구는 변경 없음 (`[범위] 통과 — baseline-2 뒤 바꿀 파일 5개 중 5개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`) |
| 기능 보존 | 통과 | 일반 등급 정가 반환(`catalog/pricing.py:14-15`), 골드 회원가 10원 미만 버림(`catalog/pricing.py:16-17`), 장바구니·주문 줄 금액 및 합계(`catalog/shop_views.py:64-66`, `catalog/shop_views.py:83-88`), 헤더 배너 표시 형식(`templates/partials/header_extra.html:11`) 모두 업무 규칙 P1~P4와 제약 4를 유지 (`[회귀 테스트] 4개 중 4개 통과`) |
| 요청 완료 | 통과 | `MEMBER_DISCOUNT_RATES` 참조를 `catalog/pricing.py:8` 한 곳으로 통합하고 뷰·템플릿의 할인율 하드코딩(`0.9`, `10%`) 및 반올림(`ROUND_HALF_UP`)을 제거해 다섯 화면(목록·상세·장바구니·주문·배너) 모두 설정을 따름 (`[재현 테스트] 3개 중 3개 통과`, `설정 반영 화면 5/5`, `설정 참조 1곳: ['catalog/pricing.py:8']`, `하드코딩 0곳: []`) |

## 필수 수정

없음

## 참고

없음
