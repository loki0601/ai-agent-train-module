"""문제 2 회원가 회귀 테스트 — 고치기 전후 모두 통과해야 한다."""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices


def _won_to_int(text):
    return int(text.replace(",", "").replace("원", ""))


class MemberPriceFeatureTests(TestCase):
    # 일반 등급에는 모든 화면에서 정가가 보인다
    def test_p1_basic_tier_uses_list_price_everywhere(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, slug="walnut-campagne", price=4350)

        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="basic")
        self.assertEqual(seen["list"], "4,350원")
        self.assertEqual(seen["detail"], "4,350원")
        self.assertEqual(seen["cart_unit"], "4,350원")
        self.assertEqual(seen["cart_line"], "8,700원")
        self.assertEqual(seen["cart_total"], "8,700원")
        self.assertEqual(seen["order_unit"], "4,350원")
        self.assertEqual(seen["order_total"], "8,700원")
        self.assertEqual(seen["banner"], "")

    # 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다
    def test_p2_gold_price_floors_under_10_won(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        cases = [
            ("walnut-campagne", "호두 깜빠뉴", 4350, "3,910원"),
            ("plain-bread", "우유 식빵", 5000, "4,500원"),
            ("mini-baguette", "미니 바게트", 2990, "2,690원"),
        ]
        for slug, name, price, expected in cases:
            make_product(name, bread, slug=slug, price=price)
            seen = screen_prices(self.client, slug, quantity=1, tier="gold")
            self.assertEqual(seen["list"], expected, f"{name} 목록 회원가 오류: {seen['list']}")
            self.assertEqual(seen["detail"], expected, f"{name} 상세 회원가 오류: {seen['detail']}")
            self.assertEqual(seen["order_unit"], expected, f"{name} 주문 단가 오류: {seen['order_unit']}")

    # 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다
    def test_p3_line_total_and_cart_total(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, slug="walnut-campagne", price=4350)

        for tier in ("basic", "gold"):
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier=tier)
            unit = _won_to_int(seen["cart_unit"])
            line = _won_to_int(seen["cart_line"])
            total = _won_to_int(seen["cart_total"])
            self.assertEqual(line, unit * 2, f"{tier} 줄 금액 오류: 단가 {unit}원 × 2 != {line}원")
            self.assertEqual(total, line, f"{tier} 합계 오류: {total}원 != {line}원")

    # 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다
    def test_p4_header_banner_matches_active_discount_rate(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, slug="walnut-campagne", price=4350)

        gold = screen_prices(self.client, "walnut-campagne", quantity=1, tier="gold")
        self.assertEqual(gold["banner"], "골드 회원 10% 할인", f"골드 배너 오류: {gold['banner']}")

        basic = screen_prices(self.client, "walnut-campagne", quantity=1, tier="basic")
        self.assertEqual(basic["banner"], "", f"일반 등급에 배너가 노출됨: {basic['banner']}")
