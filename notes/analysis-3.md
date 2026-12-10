# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

- 참고 문서: `docs/request-3.md`, `docs/rules-3.md`, `notes/problems.md`, `harness/CONTRACT-3.md`
- 분석 기준: 코드 수정 없음 (읽기 전용 분석)

## 1. 요청 흐름 추적

- URL: `reservations/urls.py` → `/reservations/new/` → `reservations.views.reservation_new`
- 규칙 판단 로직: `reservations/views.py:46-71`
  1. **휴무 요일 판단 버그 (`reservations/views.py:51`)**:
     - `int(pickup_date.strftime("%w")) == setting.closed_weekday`
     - `PickupSetting.closed_weekday`는 `0=월요일 ... 6=일요일`(`date.weekday()` 기준)이지만, `strftime("%w")`는 `0=일요일, 1=월요일 ... 6=토요일`을 반환한다.
     - 그 결과 월요일 휴무(`closed_weekday=0`) 매장에서 일요일(`%w == 0`)이 월요일 휴무로 거절되고, 정작 월요일(`%w == 1`)은 통과한다.
  2. **하루 한도 집계 버그 (`reservations/views.py:66`)**:
     - `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`
     - 같은 날짜 전체가 아니라 `pickup_at` 시각까지 완전히 같은 예약만 합산한다. 따라서 11:00에 10개가 있어도 12:00 예약 시 `already=0`으로 계산되어 3개(합 13개 > 12개)가 통과한다.

## 2. 측정값과 대조 (`measure-repro.json`)

- 월요일 픽업: 규칙(거절) vs 화면(예약 완료) — `%w == 1 != 0`으로 일치.
- 일요일 픽업: 규칙(예약 완료) vs 화면(월요일 휴무 거절) — `%w == 0 == 0`으로 일치.
- 같은 날 11:00 10개 + 12:00 3개: 규칙(남은 수량 2개 거절) vs 화면(예약 완료) — `pickup_at=pickup_at` 완전 일치 조건으로 일치.
- 규칙 일치 2/5 — 코드 추적 결과와 100% 일치.

## 3. 해결 방법 비교

| 항목 | 방법 A (추천): `reservations/views.py` 2곳 직접 수정 (서울 시각 일자 범위) | 방법 B: `reservations/status.py`처럼 파이썬 루프로 전체 예약 순회 집계 |
|---|---|---|
| 휴무 요일 | `pickup_date.weekday() == setting.closed_weekday` | 동일 |
| 하루 한도 | 서울 시각 기준 `day_start = timezone.make_aware(datetime.datetime.combine(pickup_date, datetime.time.min))`, `day_end = day_start + datetime.timedelta(days=1)` 범위로 `pickup_at__gte=day_start, pickup_at__lt=day_end` DB 집계 | 해당 매장·상품 예약을 모두 메모리로 읽어 파이썬에서 `localtime().date() == pickup_date` 필터 |
| 타임존 안전성 | UTC 저장 DB에서도 08:00 KST(=전날 23:00 UTC) 경계를 정확히 처리하며 DB `Sum` 유지 | 정확하나 예약이 늘면 메모리·쿼리 비용 증가 |
| 바꿀 파일 | **1개** (`reservations/views.py`) | 1개 (`reservations/views.py`) |

→ **방법 A 추천**: `reservations/views.py` 1개 파일만 최소 수정하면서 서울 시각 날짜 경계와 DB 집계를 정확히 유지한다.

## 4. 수정 범위 및 영향 분석

- **바꿀 파일**: `reservations/views.py`
- **건드리지 않을 파일**: `reservations/models.py`, `reservations/status.py`, `bakery/settings.py`, `catalog/`, `docs/`, `harness/*.py`
- **함께 영향받는 화면**: `reservation_new`는 `/reservations/new/` 한 화면에서만 호출되며, 규칙 판단 분기(`RP1~RP6`, 우선순위 `PRIO`, 저장·알림 `OK`) 전체가 같은 함수 안에 있어 모든 예약 규칙 회귀 테스트로 보호해야 한다.
