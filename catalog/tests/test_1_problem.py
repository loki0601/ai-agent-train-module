"""문제 1 상품 목록 재현 테스트 — 고치기 전에는 실패, 고친 뒤 통과해야 한다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store


class ProductListQueryCountTests(TestCase):
    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_independent_of_product_count(self):
        cat = make_category("케이크", "cake", display_order=1)
        stores = [make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)]

        make_products(5, category=cat, stores=stores)
        with CaptureQueriesContext(connection) as ctx5:
            res5 = self.client.get("/products/")
        self.assertEqual(res5.status_code, 200)
        q5 = len(ctx5)

        make_products(20, category=cat, stores=stores)
        with CaptureQueriesContext(connection) as ctx25:
            res25 = self.client.get("/products/")
        self.assertEqual(res25.status_code, 200)
        q25 = len(ctx25)

        self.assertEqual(
            q25,
            q5,
            f"상품 5개 → 쿼리 {q5}개, 상품 25개 → 쿼리 {q25}개({q25 - q5}개 증가)",
        )
        self.assertLessEqual(
            q25,
            8,
            f"상품 25개 목록 쿼리 수 {q25}개(기준 8개 이하 초과)",
        )
