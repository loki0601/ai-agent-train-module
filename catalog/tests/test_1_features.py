"""문제 1 상품 목록 회귀 테스트 — 고치기 전후 모두 통과해야 한다."""

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows


class ProductListFeatureTests(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_active_products_only(self):
        cake = make_category("케이크", "cake", display_order=1)
        for i in range(1, 6):
            make_product(f"판매상품 {i}", cake, is_active=True)
        make_product("판매중지 케이크", cake, is_active=False)

        rows = read_rows(self.client.get("/products/").content)
        row_names = names(rows)
        self.assertEqual(len(rows), 5, f"판매 중 상품 5개만 보여야 하나 {len(rows)}줄이 보임")
        self.assertNotIn("판매중지 케이크", row_names, "판매 중지 상품이 목록에 노출됨")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_and_name_ordering(self):
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)

        rows = read_rows(self.client.get("/products/").content)
        self.assertEqual(
            names(rows),
            ["녹차 롤", "호두 롤", "우유 식빵"],
            f"종류 순서·상품명 가나다순 정렬 불일치: {names(rows)}",
        )

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_and_limited(self):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("재료3개 케이크", cake, ingredients=["호두", "밀가루", "버터"])
        make_product("재료4개 케이크", cake, ingredients=["호두", "밀가루", "버터", "달걀"])

        rows = by_name(read_rows(self.client.get("/products/").content))
        self.assertEqual(
            rows["재료3개 케이크"]["ingredients"],
            "밀가루, 버터, 호두",
            f"재료 3개 표시 오류: {rows['재료3개 케이크']['ingredients']}",
        )
        self.assertEqual(
            rows["재료4개 케이크"]["ingredients"],
            "달걀, 밀가루, 버터 외 1개",
            f"재료 4개 표시 오류: {rows['재료4개 케이크']['ingredients']}",
        )

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_store_stock_and_soldout(self):
        cake = make_category("케이크", "cake", display_order=1)
        open1 = make_store("본점", is_open=True)
        open2 = make_store("강남점", is_open=True)
        closed = make_store("수원점", is_open=False)

        make_product(
            "정상재고 케이크",
            cake,
            stocks=[(open1, 3), (open2, 4), (closed, 10)],
            reviews=[4, 5, 3],
        )
        make_product("경계1개 케이크", cake, stocks=[(open1, 1)])
        make_product("경계0개 케이크", cake, stocks=[(open1, 0)])
        make_product("휴업전용 케이크", cake, stocks=[(closed, 5)])

        rows = by_name(read_rows(self.client.get("/products/").content))
        self.assertEqual(rows["정상재고 케이크"]["stock"], "7개", f"영업 매장 합계 오류: {rows['정상재고 케이크']['stock']}")
        self.assertEqual(rows["경계1개 케이크"]["stock"], "1개", f"재고 1개 경계 오류: {rows['경계1개 케이크']['stock']}")
        self.assertEqual(rows["경계0개 케이크"]["stock"], "품절", f"재고 0개 경계 오류: {rows['경계0개 케이크']['stock']}")
        self.assertEqual(rows["휴업전용 케이크"]["stock"], "품절", f"휴업 매장 제외 오류: {rows['휴업전용 케이크']['stock']}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_summary_and_detail_page(self):
        cake = make_category("케이크", "cake", display_order=1)
        rated = make_product("반올림 케이크", cake, slug="round-cake", reviews=[4, 4, 5, 4, (1, True)])
        empty = make_product("무별점 케이크", cake, slug="empty-cake", reviews=[])
        one = make_product("단건별점 케이크", cake, slug="one-cake", reviews=[5])

        rows = by_name(read_rows(self.client.get("/products/").content))
        self.assertEqual(rows["반올림 케이크"]["rating"], "4.3 (4)", f"별점 반올림·숨김 제외 오류: {rows['반올림 케이크']['rating']}")
        self.assertEqual(rows["무별점 케이크"]["rating"], "리뷰 없음", f"리뷰 0개 표시 오류: {rows['무별점 케이크']['rating']}")
        self.assertEqual(rows["단건별점 케이크"]["rating"], "5.0 (1)", f"리뷰 1개 표시 오류: {rows['단건별점 케이크']['rating']}")

        # 상품 상세 화면의 별점도 목록과 같게 보인다 (공용 Product.rating_summary 영향 범위)
        detail_rated = self.client.get(f"/products/{rated.slug}/")
        self.assertEqual(detail_rated.status_code, 200)
        self.assertContains(detail_rated, "4.3 (4)")

        detail_empty = self.client.get(f"/products/{empty.slug}/")
        self.assertEqual(detail_empty.status_code, 200)
        self.assertContains(detail_empty, "리뷰 없음")

        detail_one = self.client.get(f"/products/{one.slug}/")
        self.assertEqual(detail_one.status_code, 200)
        self.assertContains(detail_one, "5.0 (1)")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_product_name_links_to_detail(self):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("상세이동 케이크", cake, slug="cake-001")

        rows = by_name(read_rows(self.client.get("/products/").content))
        href = rows["상세이동 케이크"]["href"]
        self.assertEqual(href, "/products/cake-001/", f"상세 링크 경로 오류: {href}")
        res = self.client.get(href)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "상세이동 케이크")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_and_review_changes_visible_immediately(self):
        cake = make_category("케이크", "cake", display_order=1)
        open1 = make_store("본점", is_open=True)
        open2 = make_store("강남점", is_open=True)
        product = make_product("실시간 케이크", cake, stocks=[(open1, 3), (open2, 4)], reviews=[4])

        before = by_name(read_rows(self.client.get("/products/").content))["실시간 케이크"]
        self.assertEqual(before["stock"], "7개")
        self.assertEqual(before["rating"], "4.0 (1)")

        Stock.objects.filter(product=product, store=open1).update(quantity=8)
        Review.objects.create(product=product, rating=5, is_hidden=False)

        after = by_name(read_rows(self.client.get("/products/").content))["실시간 케이크"]
        self.assertEqual(after["stock"], "12개", f"재고 변경 미반영: {after['stock']}")
        self.assertEqual(after["rating"], "4.5 (2)", f"리뷰 변경 미반영: {after['rating']}")
