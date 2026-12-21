"""문제 2 골드 회원 금액이 화면마다 다르다 — 문제를 재현하는 테스트.

고치기 전에는 실패하는 것이 맞고(알려진 버그), 고친 뒤 통과해야 한다(harness/CONTRACT-2.md 「재현 테스트」 표).
맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면의 금액을 정답으로 옮겨 적지 않는다.
테스트 이름은 CONTRACT-2.md의 번호로 시작한다: test_c1_… → C1.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTests(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    # 경우: 골드, 호두 깜빠뉴(정가 4,350원) 2개 → 장바구니 단가 = 상세 회원가 3,910원, 장바구니 합계 = 주문 금액 7,820원
    def test_c1_cart_unit_matches_detail_price(self):
        # Given: 정가 4,350원 호두 깜빠뉴
        product = make_product("호두 깜빠뉴", make_category("식빵", "c1-bread"), price=4350)

        # When: 골드로 2개를 담아 주문한다
        seen = screen_prices(self.client, product.slug, 2, "gold")

        # Then: 장바구니 단가는 상세 회원가와, 장바구니 합계는 주문 금액과 같고 규칙값이다
        self.assertEqual(seen["cart_unit"], seen["detail"], "장바구니 단가와 상세 회원가가 다르다")
        self.assertEqual(seen["cart_total"], seen["order_total"], "장바구니 합계와 주문 금액이 다르다")
        self.assertEqual(seen["detail"], "3,910원", "규칙(4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림)")
        self.assertEqual(seen["cart_total"], "7,820원", "규칙(3,910 × 2)")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    # 경우: 설정 할인율 15%로 덮어쓰고 골드, 호두 깜빠뉴(정가 4,350원) 2개 → 목록 · 상세 · 장바구니 · 주문 3,690원, 배너 「골드 회원 15% 할인」
    def test_g1_all_screens_follow_rate_setting(self):
        # Given: 테스트 안에서만 골드 할인율을 15%로 바꾼다
        product = make_product("호두 깜빠뉴", make_category("식빵", "g1-bread"), price=4350)

        # When: 골드로 2개를 담아 주문한다
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(self.client, product.slug, 2, "gold")

        # Then: 다섯 화면 모두 규칙값(4,350 × 85 ÷ 100 = 3,697.5 → 3,690원 · 「골드 회원 15% 할인」)을 따른다
        report = follow_report(seen)
        not_following = {name: value for name, (ok, value) in report.items() if not ok}
        self.assertEqual(not_following, {}, f"15%를 따르지 않는 화면(보인 값): {not_following}")

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    # 경우: 앱 코드(catalog의 .py, templates의 .html) 검사 → 설정 참조 1곳, 하드코딩 0곳
    def test_g2_rate_read_once_and_not_hardcoded(self):
        # Given: 앱 코드 파일들(화면 흐름은 필요 없다)

        # When: 설정 참조 위치와 하드코딩 위치를 센다
        found = source_report()

        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조: {found['setting_reads']}")
        self.assertEqual(found["literals"], [], f"하드코딩: {found['literals']}")
