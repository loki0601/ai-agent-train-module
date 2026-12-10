"""문제 3 픽업 예약 재현 테스트 — 고치기 전에는 실패, 고친 뒤 통과해야 한다."""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts


class ReservationProblemTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        self.product = make_product("호두 깜빠뉴", bread, slug="walnut-campagne", price=4350)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    # 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다
    def test_c1_closed_weekday_rejected_and_open_sunday_accepted(self):
        with frozen_now("2026-12-01 14:00"):
            monday = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-07", "11:00")
            self.assertEqual(
                monday["message"],
                "선택한 날(월요일)은 본점 휴무일입니다.",
                f"휴무 요일(월요일) 처리 오류: {monday['message']}",
            )
            self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

            sunday = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-06", "11:00")
            self.assertTrue(sunday["ok"], f"비휴무 일요일이 거절됨: {sunday['message']}")
            self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 하루 한도는 시각이 달라도 그날 합계로 센다
    def test_c2_daily_capacity_sums_across_different_times_same_day(self):
        with frozen_now("2026-12-01 14:00"):
            first = reserve(self.client, self.store, "walnut-campagne", 10, "2026-12-02", "11:00")
            self.assertTrue(first["ok"])

            over = reserve(self.client, self.store, "walnut-campagne", 3, "2026-12-02", "12:00")
            self.assertEqual(
                over["message"],
                "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).",
                f"같은 날 다른 시각 한도 초과 처리 오류: {over['message']}",
            )
            self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

            exact = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", "12:00")
            self.assertTrue(exact["ok"], f"같은 날 다른 시각 한도 딱 채우는 2개 거절됨: {exact['message']}")

            other_day = reserve(self.client, self.store, "walnut-campagne", 10, "2026-12-03", "12:00")
            self.assertTrue(other_day["ok"], f"다른 날 예약이 거절됨: {other_day['message']}")
