"""문제 1 재현 테스트 — 목록을 여는 쿼리 수가 상품 수에 따라 늘어난다.

고치기 전에는 실패하는 것이 정상이고, 고친 뒤에는 통과해야 한다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8


def queries_for_list(client):
    with CaptureQueriesContext(connection) as captured:
        response = client.get("/products/")
    assert response.status_code == 200, f"/products/ 응답 {response.status_code}"
    return len(captured.captured_queries)


class ProductListQueryCountTest(TestCase):
    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", display_order=99)
        stores = [make_store(), make_store(), make_store(is_open=False)]

        make_products(5, category, stores)
        small = queries_for_list(self.client)
        make_products(20, category, stores)  # 합쳐서 25개
        large = queries_for_list(self.client)

        growth = large - small
        self.assertEqual(growth, 0, f"상품 5개 → 쿼리 {small}개, 상품 25개 → 쿼리 {large}개({growth}개 증가)")
        self.assertLessEqual(large, MAX_QUERIES, f"상품 25개 → 쿼리 {large}개(기준 {MAX_QUERIES}개 이하)")
