"""문제 1 상품 목록 — 지킬 기능(회귀 테스트). 고치기 전과 고친 뒤 모두 통과해야 한다.

맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다(harness/CONTRACT-1.md 「지킬 기능」 표).
테스트는 화면에 보이는 글자만 확인한다(구현은 보지 않는다).
테스트 이름은 CONTRACT-1.md의 번호로 시작한다: test_r4_… → R4.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

LIST_URL = "/products/"
# 상품 상세의 「리뷰 <별점>」 머리(templates/catalog/product_detail.html)
DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def open_list(client, url=LIST_URL):
    """목록 화면을 열어 표의 행을 화면에 보이는 글자 그대로 읽는다."""
    response = client.get(url)
    assert response.status_code == 200, f"{url} 응답 {response.status_code}(기대 200)"
    return read_rows(response.content)


def cell(client, product_name, col, url=LIST_URL):
    """목록에서 상품 한 줄의 한 칸(예: stock · rating · ingredients)."""
    return by_name(open_list(client, url))[product_name][col]


class ProductListFeatureTests(TestCase):
    # ---- R1 ----------------------------------------------------------------

    # 기능: 판매 중인 상품만 목록에 보인다 (R1) · F-CATALOG-001 · T-CATALOG-001-FUNC-001
    # 경우: 판매 중 3개(우유 식빵, 통밀 식빵, 호밀 식빵) + 판매 중지 1개(단종 식빵) → 목록 3줄, 「단종 식빵」 안 보임
    def test_r1_inactive_product_is_hidden(self):
        bread = make_category("식빵", "bread", display_order=1)
        for name in ["우유 식빵", "통밀 식빵", "호밀 식빵"]:
            make_product(name, bread)
        make_product("단종 식빵", bread, is_active=False)

        rows = open_list(self.client)

        self.assertEqual(len(rows), 3, f"판매 중 3개 + 판매 중지 1개 → 목록 {len(rows)}줄(기대 3줄)")
        self.assertNotIn("단종 식빵", names(rows), "판매 중지 상품 「단종 식빵」이 목록에 보인다")

    # ---- R2 ----------------------------------------------------------------

    # 기능: 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2) · F-CATALOG-002 · T-CATALOG-002-FUNC-001
    # 경우: 케이크(표시 순서 1)에 호두 롤, 녹차 롤 + 식빵(표시 순서 2)에 우유 식빵 → 녹차 롤, 호두 롤, 우유 식빵
    def test_r2_category_order_then_name(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", cake)  # 이름순과 다르게 「호두」를 먼저 등록한다
        make_product("녹차 롤", cake)
        make_product("우유 식빵", bread)

        shown = names(open_list(self.client))

        self.assertEqual(shown, ["녹차 롤", "호두 롤", "우유 식빵"], f"목록 순서 {shown}")

    # 기능: 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2) · F-CATALOG-002 · T-CATALOG-002-FUNC-002
    # 경우: 같은 상품에서 케이크를 표시 순서 2, 식빵을 표시 순서 1로 바꿈 → 우유 식빵, 녹차 롤, 호두 롤
    def test_r2_display_order_swapped(self):
        cake = make_category("케이크", "cake", display_order=2)  # 표시 순서를 뒤집는다
        bread = make_category("식빵", "bread", display_order=1)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        make_product("우유 식빵", bread)

        shown = names(open_list(self.client))

        self.assertEqual(shown, ["우유 식빵", "녹차 롤", "호두 롤"], f"목록 순서 {shown}")

    # ---- R3 ----------------------------------------------------------------

    def _ingredients(self, ingredients):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("시험 케이크", cake, ingredients=ingredients)
        return cell(self.client, "시험 케이크", "ingredients")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-001
    # 경우: 재료 3개(호두, 버터, 달걀 순으로 등록) → 「달걀, 버터, 호두」(「외」 없음)
    def test_r3_three_ingredients_have_no_extra(self):
        shown = self._ingredients(["호두", "버터", "달걀"])  # 이름순과 다르게 등록한다
        self.assertEqual(shown, "달걀, 버터, 호두", f"재료 3개 → 「{shown}」(「외」가 붙으면 안 된다)")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-002
    # 경우: 재료 4개(호두, 버터, 밀가루, 달걀 순으로 등록) → 「달걀, 밀가루, 버터 외 1개」
    def test_r3_four_ingredients_extra_one(self):
        shown = self._ingredients(["호두", "버터", "밀가루", "달걀"])
        self.assertEqual(shown, "달걀, 밀가루, 버터 외 1개", f"재료 4개 → 「{shown}」")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-003
    # 경우: 재료 5개(호두, 버터, 밀가루, 설탕, 달걀 순으로 등록) → 「달걀, 밀가루, 버터 외 2개」
    def test_r3_five_ingredients_extra_two(self):
        shown = self._ingredients(["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(shown, "달걀, 밀가루, 버터 외 2개", f"재료 5개 → 「{shown}」")

    # ---- R4 ----------------------------------------------------------------
    # 재고와 리뷰를 함께 세는 실수(합계가 리뷰 수만큼 부풀음)를 잡으려고 상품마다 보이는 리뷰 2개를 둔다.

    def _stock(self, stocks):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("시험 케이크", cake, stocks=stocks, reviews=[4, 5])
        return cell(self.client, "시험 케이크", "stock")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001
    # 경우: 본점 3 + 강남점 4 + 수원점(휴업) 10 → 「7개」
    def test_r4_open_stores_are_summed_closed_excluded(self):
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        shown = self._stock([(main, 3), (gangnam, 4), (suwon, 10)])
        self.assertEqual(shown, "7개", f"본점 3개 + 강남점 4개 + 휴업 수원점 10개 → 「{shown}」(기대 「7개」)")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-002
    # 경우: 영업 매장 재고 1개 → 「1개」
    def test_r4_one_in_stock_shows_count(self):
        shown = self._stock([(make_store("본점"), 1)])
        self.assertEqual(shown, "1개", f"영업 매장 재고 1개 → 「{shown}」(기대 「1개」)")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-003
    # 경우: 영업 매장 재고 0개 → 「품절」
    def test_r4_zero_in_stock_is_soldout(self):
        shown = self._stock([(make_store("본점"), 0)])
        self.assertEqual(shown, "품절", f"영업 매장 재고 0개 → 「{shown}」(기대 「품절」)")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-004
    # 경우: 휴업 매장에만 재고 5개 → 「품절」
    def test_r4_only_closed_store_stock_is_soldout(self):
        shown = self._stock([(make_store("수원점", is_open=False), 5)])
        self.assertEqual(shown, "품절", f"휴업 매장에만 재고 5개 → 「{shown}」(기대 「품절」)")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-005
    # 경우: 재고 기록 없음 → 「품절」
    def test_r4_no_stock_rows_is_soldout(self):
        shown = self._stock([])
        self.assertEqual(shown, "품절", f"재고 기록 없음 → 「{shown}」(기대 「품절」)")

    # ---- R5 ----------------------------------------------------------------

    def _rating(self, reviews):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("시험 케이크", cake, reviews=reviews)
        return cell(self.client, "시험 케이크", "rating")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-001
    # 경우: 보이는 리뷰 4, 4, 5, 4점 + 숨김 1점 → 「4.3 (4)」
    def test_r5_hidden_review_is_excluded_and_rounds_half_up(self):
        shown = self._rating([4, 4, 5, 4, (1, True)])  # 평균 4.25
        self.assertEqual(shown, "4.3 (4)", f"보이는 리뷰 4 · 4 · 5 · 4점 + 숨김 1점 → 「{shown}」(기대 「4.3 (4)」)")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-002
    # 경우: 보이는 리뷰 4점 19개 + 5점 6개 → 「4.2 (25)」
    def test_r5_rounds_down_below_half(self):
        shown = self._rating([4] * 19 + [5] * 6)  # 106 ÷ 25 = 4.24
        self.assertEqual(shown, "4.2 (25)", f"보이는 리뷰 25개(합 106점) → 「{shown}」(기대 「4.2 (25)」)")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-003
    # 경우: 보이는 리뷰 5점 1개 → 「5.0 (1)」
    def test_r5_integer_average_keeps_one_decimal(self):
        shown = self._rating([5])
        self.assertEqual(shown, "5.0 (1)", f"보이는 리뷰 1개(5점) → 「{shown}」(기대 「5.0 (1)」)")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-004
    # 경우: 리뷰 없음 → 「리뷰 없음」
    def test_r5_no_reviews(self):
        shown = self._rating([])
        self.assertEqual(shown, "리뷰 없음", f"리뷰 0개 → 「{shown}」(기대 「리뷰 없음」)")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-005
    # 경우: 숨김 리뷰 1점 1개만 → 「리뷰 없음」
    def test_r5_only_hidden_reviews_is_no_reviews(self):
        shown = self._rating([(1, True)])
        self.assertEqual(shown, "리뷰 없음", f"숨김 리뷰 1개만 → 「{shown}」(기대 「리뷰 없음」)")

    # ---- R6 ----------------------------------------------------------------

    # 기능: 상품명을 누르면 그 상품의 상세 화면으로 간다 (R6) · F-CATALOG-006 · T-CATALOG-006-FUNC-001
    # 경우: slug가 cake-001인 상품 → 상품명 링크 「/products/cake-001/」, 누르면 상세 화면이 열린다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("시험 케이크", cake, slug="cake-001")

        href = by_name(open_list(self.client))["시험 케이크"]["href"]

        self.assertEqual(href, "/products/cake-001/", f"상품명 링크 「{href}」(기대 「/products/cake-001/」)")
        self.assertEqual(self.client.get(href).status_code, 200, "링크를 누르면 상세 화면이 열려야 한다")

    # ---- R7 ----------------------------------------------------------------
    # 같은 클라이언트로 두 번 요청한다: 첫 요청의 화면을 저장해 두었다가 다시 보여 주면 예전 값이 나온다.

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) · F-CATALOG-007 · T-CATALOG-007-FUNC-001
    # 경우: 본점 3 + 강남점 4로 연 뒤 본점 재고를 8로 바꿔 다시 열기 → 「7개」에서 「12개」로
    def test_r7_stock_change_shows_on_next_request(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        cake = make_category("케이크", "cake", display_order=1)
        make_product("시험 케이크", cake, stocks=[(main, 3), (gangnam, 4)])
        before = cell(self.client, "시험 케이크", "stock")

        Stock.objects.filter(store=main).update(quantity=8)
        after = cell(self.client, "시험 케이크", "stock")

        self.assertEqual(before, "7개", f"처음 재고 → 「{before}」(기대 「7개」)")
        self.assertEqual(after, "12개", f"본점 재고를 3개 → 8개로 바꾼 뒤 → 「{after}」(기대 「12개」 = 8 + 4)")

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) · F-CATALOG-007 · T-CATALOG-007-FUNC-002
    # 경우: 보이는 리뷰 4, 4, 5, 4점으로 연 뒤 5점 리뷰를 하나 더해 다시 열기 → 「4.3 (4)」에서 「4.4 (5)」로
    def test_r7_review_change_shows_on_next_request(self):
        cake = make_category("케이크", "cake", display_order=1)
        product = make_product("시험 케이크", cake, reviews=[4, 4, 5, 4])
        before = cell(self.client, "시험 케이크", "rating")

        Review.objects.create(product=product, rating=5)
        after = cell(self.client, "시험 케이크", "rating")

        self.assertEqual(before, "4.3 (4)", f"처음 별점 → 「{before}」(기대 「4.3 (4)」)")
        self.assertEqual(after, "4.4 (5)", f"5점 리뷰를 하나 더한 뒤 → 「{after}」(기대 「4.4 (5)」 = 22 ÷ 5)")

    # ---- C1 ----------------------------------------------------------------

    def _cake_and_bread(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        make_product("우유 식빵", bread)

    # 기능: 종류 필터로 그 종류의 상품만 걸러 보고, 목록에 상품의 종류가 보인다 (C1) · F-CATALOG-008 · T-CATALOG-008-FUNC-001
    # 경우: 케이크 2개(녹차 롤, 호두 롤) + 식빵 1개(우유 식빵)에서 ?category=cake 열기 → 2줄, 종류 칸 「케이크」, 「케이크」
    def test_c1_category_filter_shows_only_that_category(self):
        self._cake_and_bread()

        rows = open_list(self.client, "/products/?category=cake")

        self.assertEqual(names(rows), ["녹차 롤", "호두 롤"], f"?category=cake 목록 {names(rows)}")
        self.assertEqual([r["category"] for r in rows], ["케이크", "케이크"], "종류 칸이 모두 「케이크」여야 한다")

    # 기능: 종류 필터로 그 종류의 상품만 걸러 보고, 목록에 상품의 종류가 보인다 (C1) · F-CATALOG-008 · T-CATALOG-008-FUNC-002
    # 경우: 같은 데이터에서 전체 목록 열기 → 3줄, 종류 칸 「케이크」, 「케이크」, 「식빵」
    def test_c1_category_column_without_filter(self):
        self._cake_and_bread()

        rows = open_list(self.client)

        self.assertEqual(len(rows), 3, f"전체 목록 {len(rows)}줄(기대 3줄)")
        self.assertEqual([r["category"] for r in rows], ["케이크", "케이크", "식빵"], "줄마다 종류 칸이 달라졌다")

    # ---- C2 ----------------------------------------------------------------

    # 기능: 판매 중인 상품을 한 화면에 모두 보인다(페이지를 나누지 않는다) (C2) · F-CATALOG-009 · T-CATALOG-009-FUNC-001
    # 경우: 판매 중 25개 → 목록 25줄이 한 번에 보임
    def test_c2_all_active_products_on_one_page(self):
        bread = make_category("식빵", "bread", display_order=1)
        for i in range(25):
            make_product(f"식빵 {i:02d}", bread)

        rows = open_list(self.client)

        self.assertEqual(len(rows), 25, f"판매 중 25개 → 한 화면에 {len(rows)}줄(기대 25줄)")

    # ---- C3 ----------------------------------------------------------------

    def _detail_rating(self, slug):
        html = self.client.get(f"/products/{slug}/").content.decode("utf-8")
        found = DETAIL_RATING.search(html)
        return " ".join(found.group(1).split()) if found else None

    # 기능: 상품 상세의 리뷰 머리 별점이 목록과 같은 값이다 (C3) · F-CATALOG-010 · T-CATALOG-010-FUNC-001
    # 경우: 보이는 리뷰 4, 4, 5, 4점 + 숨김 1점 → 상세 「4.3 (4)」, 목록과 같음
    def test_c3_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake", display_order=1)
        product = make_product("시험 케이크", cake, reviews=[4, 4, 5, 4, (1, True)])

        in_list = cell(self.client, "시험 케이크", "rating")
        in_detail = self._detail_rating(product.slug)

        self.assertEqual(in_detail, "4.3 (4)", f"상세 별점 「{in_detail}」(기대 「4.3 (4)」, 숨김 1점은 뺀다)")
        self.assertEqual(in_list, in_detail, f"목록 「{in_list}」와 상세 「{in_detail}」가 같아야 한다")

    # 기능: 상품 상세의 리뷰 머리 별점이 목록과 같은 값이다 (C3) · F-CATALOG-010 · T-CATALOG-010-FUNC-002
    # 경우: 보이는 리뷰 없음 → 상세 「리뷰 없음」, 목록과 같음
    def test_c3_detail_without_reviews(self):
        cake = make_category("케이크", "cake", display_order=1)
        product = make_product("시험 케이크", cake)

        in_list = cell(self.client, "시험 케이크", "rating")
        in_detail = self._detail_rating(product.slug)

        self.assertEqual(in_detail, "리뷰 없음", f"상세 별점 「{in_detail}」(기대 「리뷰 없음」)")
        self.assertEqual(in_list, in_detail, f"목록 「{in_list}」와 상세 「{in_detail}」가 같아야 한다")
