"""문제 2 회원가 — 지킬 기능(회귀 테스트). 고치기 전과 고친 뒤 모두 통과해야 한다.

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다(harness/CONTRACT-2.md 「지킬 기능」 표).
테스트는 화면에 보이는 금액 · 문구만 확인한다(구현은 보지 않는다).
테스트 이름은 CONTRACT-2.md의 번호로 시작한다: test_p2_… → P2.
장바구니의 골드 단가 · 줄 금액 · 합계는 지금 틀리게 나오므로 여기서 보지 않는다(재현 테스트 C1이 맡는다).
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices, set_tier


class MemberPriceFeatureTests(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    # 경우: 정가 4,350원 상품을 일반 등급으로 → 4,350원, 같은 상품을 골드 등급으로 → 3,910원, 일반 등급, 정가 2,995원 상품 3개 → 단가 2,995원 · 줄 금액 8,985원 · 배너 없음
    def test_p1_basic_tier_sees_list_price(self):
        # Given: 정가 4,350원 상품과 정가 2,995원 상품
        bread = make_category("식빵", "p1-bread")
        walnut = make_product("호두 깜빠뉴", bread, price=4350)
        sourdough = make_product("사워도우", bread, price=2995)

        # When: 일반 등급으로 4,350원 상품 1개 / 골드 등급으로 같은 상품 1개 / 일반 등급으로 2,995원 상품 3개를 담아 주문
        basic = screen_prices(self.client, walnut.slug, 1, "basic")
        gold = screen_prices(self.client, walnut.slug, 1, "gold")
        three = screen_prices(self.client, sourdough.slug, 3, "basic")

        # Then: 일반 등급은 정가, 골드는 회원가(장바구니 단가는 C1이 맡는다), 3개 주문은 단가 · 줄 금액 · 배너
        with self.subTest(경우="일반 등급, 정가 4,350원"):
            for screen in ("list", "detail", "cart_unit", "order_unit"):
                self.assertEqual(basic[screen], "4,350원", f"일반 등급 {screen} 화면")
        with self.subTest(경우="골드 등급, 정가 4,350원"):
            for screen in ("list", "detail", "order_unit"):
                self.assertEqual(gold[screen], "3,910원", f"골드 등급 {screen} 화면")
        with self.subTest(경우="일반 등급, 정가 2,995원 3개"):
            self.assertEqual(three["cart_unit"], "2,995원")
            self.assertEqual(three["cart_line"], "8,985원")
            self.assertEqual(three["order_unit"], "2,995원")
            self.assertEqual(three["banner"], "", "일반 등급에는 배너가 없어야 한다")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    # 경우: 골드, 정가 4,350원(버릴 끝자리가 있다) → 3,910원, 골드, 정가 5,000원(버릴 끝자리가 없다) → 4,500원
    def test_p2_gold_price_drops_under_ten_won(self):
        for price, shown in [(4350, "3,910원"), (5000, "4,500원")]:  # 데이터셋 한 줄 = 한 행
            with self.subTest(정가=price):
                # Given: 정가가 price인 상품
                product = make_product("시험 빵", make_category("식빵", f"p2-{price}"), price=price)

                # When: 골드로 목록 · 상세 · 주문을 따라 간다
                seen = screen_prices(self.client, product.slug, 1, "gold")

                # Then: 목록 · 상세 · 주문 단가가 규칙으로 계산한 회원가
                for screen in ("list", "detail", "order_unit"):
                    self.assertEqual(seen[screen], shown, f"골드 {screen} 화면, 정가 {price}원")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    # 경우: 골드 주문, 회원가 3,910원 상품 2개 → 줄 금액 7,820원, 골드 주문, 3,910원 2개 + 4,500원 1개 → 주문 금액 12,320원
    def test_p3_line_total_and_order_total(self):
        bread = make_category("식빵", "p3-bread")
        # Given: 회원가 3,910원 상품(정가 4,350원)과 회원가 4,500원 상품(정가 5,000원)
        walnut = make_product("호두 깜빠뉴", bread, price=4350)
        plain = make_product("플레인 빵", bread, price=5000)

        # When: 골드로 3,910원 상품 2개만 주문 / 3,910원 2개 + 4,500원 1개를 함께 주문
        two = screen_prices(self.client, walnut.slug, 2, "gold")
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        self.client.post(f"/cart/add/{walnut.slug}/", {"quantity": 2})
        self.client.post(f"/cart/add/{plain.slug}/", {"quantity": 1})
        page = self.client.post("/order/", follow=True).content.decode("utf-8")
        mixed_total = " ".join(re.sub(r"<[^>]+>", "", re.search(r'id="order-total"[^>]*>(.*?)</', page, re.S).group(1)).split())

        # Then: 주문 완료 금액
        with self.subTest(경우="3,910원 2개"):
            self.assertEqual(two["order_total"], "7,820원")
        with self.subTest(경우="3,910원 2개 + 4,500원 1개"):
            self.assertEqual(mixed_total, "12,320원")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    # 경우: 할인율 10%인 골드 등급 → 「골드 회원 10% 할인」
    def test_p4_banner_shows_applied_rate(self):
        for shown in ["골드 회원 10% 할인"]:  # 데이터셋 한 줄 = 한 행
            with self.subTest(할인율="10%"):
                # Given: 운영 설정의 할인율 10%, 상품 하나
                product = make_product("호두 깜빠뉴", make_category("식빵", "p4-bread"), price=4350)

                # When: 골드로 화면을 따라 간다
                seen = screen_prices(self.client, product.slug, 1, "gold")

                # Then: 헤더 배너 문구
                self.assertEqual(seen["banner"], shown)
