"""문제 1 상품 목록 — 문제를 재현하는 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

통과 조건은 harness/CONTRACT-1.md 「재현 테스트」 표의 G1이다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store


class QueryCountTests(TestCase):
    def _queries_for_list(self):
        """목록 `/products/`를 한 번 열 때 DB로 나간 쿼리 수."""
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        self.assertEqual(response.status_code, 200, f"/products/ 응답 {response.status_code}(기대 200)")
        return len(captured.captured_queries)

    # 기능: 목록을 여는 쿼리 수가 상품 수와 무관하다 (G1) · F-CATALOG-011 · T-CATALOG-011-REG-001
    # 경우: 같은 종류와 같은 매장에 상품 5개, 이어서 합쳐서 25개 → 목록 쿼리 수가 같고(증가 0개) 8개 이하
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]

        make_products(5, category, stores)
        few = self._queries_for_list()
        make_products(20, category, stores)  # 합쳐서 25개
        many = self._queries_for_list()

        self.assertTrue(
            many == few and many <= 8,
            f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가). "
            "기준: 증가 0개, 쿼리 8개 이하",
        )
