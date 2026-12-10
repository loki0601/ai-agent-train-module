"""문제 3 픽업 예약 회귀 테스트 — 고치기 전후 모두 통과해야 한다."""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts


class ReservationFeatureTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        self.product = make_product("호두 깜빠뉴", bread, slug="walnut-campagne", price=4350)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    # 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다
    def test_ok_valid_reservation_saves_reservation_and_notification(self):
        with frozen_now("2026-12-01 14:00"):
            res = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", "11:00")
        self.assertTrue(res["ok"], f"정상 예약이 거절됨: {res['message']}")
        self.assertIn("예약 완료: 확인 번호 P", res["message"])
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다
    def test_rp2_opening_and_last_pickup_boundaries(self):
        with frozen_now("2026-12-01 14:00"):
            bad_early = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-02", "07:59")
            bad_late = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-02", "19:31")
            self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})
            ok_open = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-02", "08:00")
            ok_last = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-02", "19:30")

        self.assertEqual(bad_early["message"], "픽업 시각은 08:00~19:30 사이여야 합니다.")
        self.assertEqual(bad_late["message"], "픽업 시각은 08:00~19:30 사이여야 합니다.")
        self.assertTrue(ok_open["ok"], f"08:00 경계 거절됨: {ok_open['message']}")
        self.assertTrue(ok_last["ok"], f"19:30 경계 거절됨: {ok_last['message']}")

    # 픽업은 지금부터 2시간 뒤부터 받는다
    def test_rp3_two_hour_lead_time_boundary(self):
        with frozen_now("2026-12-01 14:00"):
            too_soon = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-01", "15:59")
            self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})
            exact = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-01", "16:00")

        self.assertEqual(too_soon["message"], "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다.")
        self.assertTrue(exact["ok"], f"2시간 정각 경계 거절됨: {exact['message']}")

    # 픽업 날짜는 오늘부터 7일 이내만 받는다
    def test_rp4_seven_day_window_boundary(self):
        with frozen_now("2026-12-01 14:00"):
            past = reserve(self.client, self.store, "walnut-campagne", 1, "2026-11-30", "11:00")
            day8 = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-09", "11:00")
            self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})
            day7 = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-08", "11:00")

        self.assertEqual(past["message"], "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다.")
        self.assertEqual(day8["message"], "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다.")
        self.assertTrue(day7["ok"], f"7일째 경계 거절됨: {day7['message']}")

    # 한 번에 1~10개만 받는다
    def test_rp5_quantity_boundaries(self):
        with frozen_now("2026-12-01 14:00"):
            zero = reserve(self.client, self.store, "walnut-campagne", 0, "2026-12-02", "11:00")
            eleven = reserve(self.client, self.store, "walnut-campagne", 11, "2026-12-02", "11:00")
            self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})
            one = reserve(self.client, self.store, "walnut-campagne", 1, "2026-12-02", "11:00")
            ten = reserve(self.client, self.store, "walnut-campagne", 10, "2026-12-03", "11:00")

        self.assertEqual(zero["message"], "한 번에 1~10개까지 예약할 수 있습니다.")
        self.assertEqual(eleven["message"], "한 번에 1~10개까지 예약할 수 있습니다.")
        self.assertTrue(one["ok"], f"1개 경계 거절됨: {one['message']}")
        self.assertTrue(ten["ok"], f"10개 경계 거절됨: {ten['message']}")

    # 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다
    def test_rp6_same_slot_daily_capacity_and_exact_boundary(self):
        with frozen_now("2026-12-01 14:00"):
            first = reserve(self.client, self.store, "walnut-campagne", 10, "2026-12-02", "11:00")
            over = reserve(self.client, self.store, "walnut-campagne", 3, "2026-12-02", "11:00")
            self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
            exact = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", "11:00")

        self.assertTrue(first["ok"])
        self.assertEqual(over["message"], "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).")
        self.assertTrue(exact["ok"], f"한도 딱 채우는 2개 거절됨: {exact['message']}")
        self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 2})

    # 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다
    def test_prio_violation_message_priority(self):
        with frozen_now("2026-12-01 14:00"):
            r1 = reserve(self.client, self.store, "walnut-campagne", 11, "2026-12-09", "19:45")
            r2 = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-09", "19:45")
            r3 = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-01", "07:30")

        self.assertEqual(r1["message"], "한 번에 1~10개까지 예약할 수 있습니다.")
        self.assertEqual(r2["message"], "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다.")
        self.assertEqual(r3["message"], "픽업 시각은 08:00~19:30 사이여야 합니다.")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})
