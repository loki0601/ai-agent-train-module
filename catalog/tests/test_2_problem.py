"""문제 2 회원가 재현 테스트 — 고치기 전에는 실패, 고친 뒤 통과해야 한다."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTests(TestCase):
    # 장바구니 단가도 상세 화면의 회원가와 같다
    def test_c1_cart_unit_matches_detail_and_order(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, slug="walnut-campagne", price=4350)

        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        self.assertEqual(
            seen["cart_unit"],
            seen["detail"],
            f"장바구니 단가 {seen['cart_unit']} != 상세 회원가 {seen['detail']}",
        )
        self.assertEqual(
            seen["cart_total"],
            seen["order_total"],
            f"장바구니 합계 {seen['cart_total']} != 주문 금액 {seen['order_total']}",
        )

    # 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다
    def test_g1_all_five_screens_follow_discount_setting(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, slug="walnut-campagne", price=4350)

        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        report = follow_report(seen)
        not_following = [f"{name}({val})" for name, (ok, val) in report.items() if not ok]
        self.assertEqual(
            not_following,
            [],
            f"할인율 15% 미반영 화면 {len(not_following)}곳: {', '.join(not_following)}",
        )

    # 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다
    def test_g2_single_setting_read_and_no_hardcoded_literals(self):
        found = source_report()
        self.assertEqual(
            len(found["setting_reads"]),
            1,
            f"설정 참조 1곳이어야 하나 {len(found['setting_reads'])}곳: {found['setting_reads']}",
        )
        self.assertEqual(
            len(found["literals"]),
            0,
            f"하드코딩 0곳이어야 하나 {len(found['literals'])}곳: {found['literals']}",
        )
