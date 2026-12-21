# 기능 · 코드 · 테스트 매핑

파일을 고쳤을 때 그 영향 범위의 테스트만 먼저 골라 돌리려고 기능 · 코드 · 테스트를 한 표로 잇는다.
선별 규칙과 유지 규칙은 CLAUDE.md 「공통 규칙」, ID 규칙은 「이름 규칙」을 따른다. 문제 1 · 2 · 3 모두 같은 기준이다.

- 한 행 = 기능 하나. 열: 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름 (경우 → 정답)) | 검증 기준 번호
- 코드 칸의 「공용」 = 모든 화면이 실행하는 파일이다. 그 파일이 바뀌면 일부 테스트가 아니라 전부 돌린다.
- **테스트 칸 형식(이 파일을 만들고 고치는 기준)**: 테스트마다 `T-… → 테스트 이름 (경우 → 정답)`으로 적고, 여럿은 ` · `로 잇는다. 괄호 안의 글은 그 테스트 바로 위 `# 경우:` 주석과 글자까지 같아야 한다. 경우와 정답은 체크리스트(`notes/keep-N.md`)의 정답 데이터셋과 테스트 본문에서 옮기고 지어내지 않는다.
- 테스트 칸이 비어 있으면(`-`) 아직 테스트를 만들기 전인 기능이다. ID 검사 테스트(`catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`)가 건너뛴다.
- 테스트 파일 위에는 주석 두 줄이 있다: `# 기능: 기능 이름 (검증 기준 번호) · F-… · T-…` / `# 경우: 입력 → 정답`. 매핑 · 주석 ID · 함수 이름 · 경우 줄은 `catalog/tests/ids.py`가 맞춰 본다.
- 문제 1 테스트(`test_1_*.py` · `test_smoke.py`)의 주석은 문제 2 · 3과 같은 기준으로 맞췄다(함수 이름과 본문은 그대로, 주석만 한 번 고쳤다).
- 쓰는 사람: 두 담당(문제 2 · 3)이 매핑을 직접 쓰지 않는다. 두 담당의 보고를 받아 메인 대화가 한 번에 적는다.

## 공용 파일 (모든 화면이 실행한다 — 바뀌면 테스트를 전부 돌린다)

- `catalog/models.py` — 모든 화면이 `Product` 등 모델을 읽는다.
- `catalog/urls.py` · `bakery/urls.py` — 모든 주소가 여기서 연결된다.
- `bakery/settings.py` — 앱 · 템플릿 · 컨텍스트 프로세서 설정.
- `catalog/context_processors.py` — 설정(`bakery/settings.py`)에 등록되어 모든 템플릿 그리기에서 실행한다.
- `templates/base.html` · `templates/partials/nav_extra.html` · `templates/partials/header_extra.html` — 모든 화면 템플릿이 이어받거나 끼워 넣는다.

## 문제 1 — 상품 목록 (CATALOG)

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름 (경우 → 정답)) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list` | T-CATALOG-001-FUNC-001 → test_r1_inactive_product_is_hidden (판매 중 3개(우유 식빵, 통밀 식빵, 호밀 식빵) + 판매 중지 1개(단종 식빵) → 목록 3줄, 「단종 식빵」 안 보임) | 문제 1 · R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name (케이크(표시 순서 1)에 호두 롤, 녹차 롤 + 식빵(표시 순서 2)에 우유 식빵 → 녹차 롤, 호두 롤, 우유 식빵) · T-CATALOG-002-FUNC-002 → test_r2_display_order_swapped (같은 상품에서 케이크를 표시 순서 2, 식빵을 표시 순서 1로 바꿈 → 우유 식빵, 녹차 롤, 호두 롤) | 문제 1 · R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/models.py:Product.ingredient_names`(공용) · `templates/catalog/product_list.html` | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_have_no_extra (재료 3개(호두, 버터, 달걀 순으로 등록) → 「달걀, 버터, 호두」(「외」 없음)) · T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_extra_one (재료 4개(호두, 버터, 밀가루, 달걀 순으로 등록) → 「달걀, 밀가루, 버터 외 1개」) · T-CATALOG-003-FUNC-003 → test_r3_five_ingredients_extra_two (재료 5개(호두, 버터, 밀가루, 설탕, 달걀 순으로 등록) → 「달걀, 밀가루, 버터 외 2개」) | 문제 1 · R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/models.py:Product.stock_total`(공용) · `templates/catalog/product_list.html` | T-CATALOG-004-FUNC-001 → test_r4_open_stores_are_summed_closed_excluded (본점 3 + 강남점 4 + 수원점(휴업) 10 → 「7개」) · T-CATALOG-004-FUNC-002 → test_r4_one_in_stock_shows_count (영업 매장 재고 1개 → 「1개」) · T-CATALOG-004-FUNC-003 → test_r4_zero_in_stock_is_soldout (영업 매장 재고 0개 → 「품절」) · T-CATALOG-004-FUNC-004 → test_r4_only_closed_store_stock_is_soldout (휴업 매장에만 재고 5개 → 「품절」) · T-CATALOG-004-FUNC-005 → test_r4_no_stock_rows_is_soldout (재고 기록 없음 → 「품절」) | 문제 1 · R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | `catalog/models.py:Product.rating_summary`(공용) · `templates/catalog/product_list.html` | T-CATALOG-005-FUNC-001 → test_r5_hidden_review_is_excluded_and_rounds_half_up (보이는 리뷰 4, 4, 5, 4점 + 숨김 1점 → 「4.3 (4)」) · T-CATALOG-005-FUNC-002 → test_r5_rounds_down_below_half (보이는 리뷰 4점 19개 + 5점 6개 → 「4.2 (25)」) · T-CATALOG-005-FUNC-003 → test_r5_integer_average_keeps_one_decimal (보이는 리뷰 5점 1개 → 「5.0 (1)」) · T-CATALOG-005-FUNC-004 → test_r5_no_reviews (리뷰 없음 → 「리뷰 없음」) · T-CATALOG-005-FUNC-005 → test_r5_only_hidden_reviews_is_no_reviews (숨김 리뷰 1점 1개만 → 「리뷰 없음」) | 문제 1 · R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `templates/catalog/product_list.html` · `catalog/urls.py:product_detail`(공용) | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail (slug가 cake-001인 상품 → 상품명 링크 「/products/cake-001/」, 누르면 상세 화면이 열린다) | 문제 1 · R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/views.py:product_list` · `catalog/models.py:Product.stock_total`(공용) · `catalog/models.py:Product.rating_summary`(공용) | T-CATALOG-007-FUNC-001 → test_r7_stock_change_shows_on_next_request (본점 3 + 강남점 4로 연 뒤 본점 재고를 8로 바꿔 다시 열기 → 「7개」에서 「12개」로) · T-CATALOG-007-FUNC-002 → test_r7_review_change_shows_on_next_request (보이는 리뷰 4, 4, 5, 4점으로 연 뒤 5점 리뷰를 하나 더해 다시 열기 → 「4.3 (4)」에서 「4.4 (5)」로) | 문제 1 · R7 |
| F-CATALOG-008 | 종류 필터로 그 종류의 상품만 걸러 보고, 목록에 상품의 종류가 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-008-FUNC-001 → test_c1_category_filter_shows_only_that_category (케이크 2개(녹차 롤, 호두 롤) + 식빵 1개(우유 식빵)에서 ?category=cake 열기 → 2줄, 종류 칸 「케이크」, 「케이크」) · T-CATALOG-008-FUNC-002 → test_c1_category_column_without_filter (같은 데이터에서 전체 목록 열기 → 3줄, 종류 칸 「케이크」, 「케이크」, 「식빵」) | 문제 1 · C1 |
| F-CATALOG-009 | 판매 중인 상품을 한 화면에 모두 보인다(페이지를 나누지 않는다) | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-009-FUNC-001 → test_c2_all_active_products_on_one_page (판매 중 25개 → 목록 25줄이 한 번에 보임) | 문제 1 · C2 |
| F-CATALOG-010 | 상품 상세의 리뷰 머리 별점이 목록과 같은 값이다 | `catalog/models.py:Product.rating_summary`(공용) · `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html` | T-CATALOG-010-FUNC-001 → test_c3_detail_rating_matches_list (보이는 리뷰 4, 4, 5, 4점 + 숨김 1점 → 상세 「4.3 (4)」, 목록과 같음) · T-CATALOG-010-FUNC-002 → test_c3_detail_without_reviews (보이는 리뷰 없음 → 상세 「리뷰 없음」, 목록과 같음) | 문제 1 · C3 |
| F-CATALOG-011 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list` · `catalog/models.py:Product.ingredient_names`(공용) · `catalog/models.py:Product.stock_total`(공용) · `catalog/models.py:Product.rating_summary`(공용) | T-CATALOG-011-REG-001 → test_g1_query_count_does_not_grow_with_products (같은 종류와 같은 매장에 상품 5개, 이어서 합쳐서 25개 → 목록 쿼리 수가 같고(증가 0개) 8개 이하) | 문제 1 · G1 |

## 공통 — 화면 열림 (COMMON)

업무 규칙이 없는 공통 기능이다. 검증 기준(`CONTRACT-N.md`)에 번호가 없고 `check.py all`의 「공통 테스트」가 돌린다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름 (경우 → 정답)) | 검증 기준 번호 |
|---|---|---|---|---|
| F-COMMON-001 | 주요 화면(홈, 상품 목록, 종류 필터, 상품 상세)이 열린다 | `catalog/views.py:home` · `catalog/views.py:product_list` · `catalog/shop_views.py:product_detail` · `catalog/urls.py`(공용) | T-COMMON-001-FUNC-001 → test_pages_open (홈, 상품 목록, ?category=cake, 상품 상세 4개 주소 열기 → 모두 응답 200) | 공통 테스트 |

## 문제 2 — 회원가 (PRICING)

2단계(원인 분석) 보고로 채웠다(`notes/analysis-2.md`). 번호는 `harness/CONTRACT-2.md`의 「지킬 기능」 표(P1~P4 → 001~004) 다음 「재현 테스트」 표(C1 · G1 · G2 → 005~007) 순서다. 테스트 칸은 3단계(테스트)에서 채운다. `catalog/pricing.py`는 수정 단계(4단계)에서 만들 새 파일이라 아직 없다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름 (경우 → 정답)) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `catalog/pricing.py`(새 파일 예정) · `catalog/context_processors.py:member`(공용) | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price (정가 4,350원 상품을 일반 등급으로 → 4,350원, 같은 상품을 골드 등급으로 → 3,910원, 일반 등급, 정가 2,995원 상품 3개 → 단가 2,995원 · 줄 금액 8,985원 · 배너 없음) | 문제 2 · P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | `catalog/pricing.py`(새 파일 예정) · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` | T-PRICING-002-FUNC-001 → test_p2_gold_price_drops_under_ten_won (골드, 정가 4,350원(버릴 끝자리가 있다) → 3,910원, 골드, 정가 5,000원(버릴 끝자리가 없다) → 4,500원) | 문제 2 · P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `templates/catalog/cart.html` · `templates/catalog/order_complete.html` | T-PRICING-003-FUNC-001 → test_p3_line_total_and_order_total (골드 주문, 회원가 3,910원 상품 2개 → 줄 금액 7,820원, 골드 주문, 3,910원 2개 + 4,500원 1개 → 주문 금액 12,320원) | 문제 2 · P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | `templates/partials/header_extra.html`(공용) · `catalog/context_processors.py:member`(공용) · `catalog/pricing.py`(새 파일 예정) | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate (할인율 10%인 골드 등급 → 「골드 회원 10% 할인」) | 문제 2 · P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:order_create` · `catalog/pricing.py`(새 파일 예정) | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail_price (골드, 호두 깜빠뉴(정가 4,350원) 2개 → 장바구니 단가 = 상세 회원가 3,910원, 장바구니 합계 = 주문 금액 7,820원) | 문제 2 · C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | `catalog/pricing.py`(새 파일 예정) · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `catalog/context_processors.py:member`(공용) · `templates/partials/header_extra.html`(공용) | T-PRICING-006-REG-001 → test_g1_all_screens_follow_rate_setting (설정 할인율 15%로 덮어쓰고 골드, 호두 깜빠뉴(정가 4,350원) 2개 → 목록 · 상세 · 장바구니 · 주문 3,690원, 배너 「골드 회원 15% 할인」) | 문제 2 · G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | `catalog/pricing.py`(새 파일 예정) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` | T-PRICING-007-REG-001 → test_g2_rate_read_once_and_not_hardcoded (앱 코드(catalog의 .py, templates의 .html) 검사 → 설정 참조 1곳, 하드코딩 0곳) | 문제 2 · G2 |

## 문제 3 — 픽업 예약 (PICKUP)

2단계(원인 분석) 보고로 채웠다(`notes/analysis-3.md`). 번호는 `harness/CONTRACT-3.md`의 「지킬 기능」 표(OK · RP2 · RP3 · RP4 · RP5 · RP6 · PRIO → 001~007) 다음 「재현 테스트」 표(C1 · C2 → 008 · 009) 순서다. 테스트 칸은 3단계(테스트)에서 채운다. 이 문제의 코드는 예약 화면에서만 실행되어 「공용」 파일이 없다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름 (경우 → 정답)) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new` · `reservations/models.py:Reservation` · `reservations/models.py:Notification` | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saved_with_notification (수요일 11:00, 2개 → 「예약 완료」, 예약 1건, 알림 1건) | 문제 3 · OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` · `reservations/models.py:PickupSetting` | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours_until_30_min_before_close (19:30 → 예약 완료, 19:31 → 「픽업 시각은 08:00~19:30 사이여야 합니다.」, 08:00 → 예약 완료, 07:59 → 같은 안내로 거절) | 문제 3 · RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now (지금이 14:00일 때 16:00 → 예약 완료, 지금이 14:00일 때 15:59 → 「픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다.」) | 문제 3 · RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days (7일째 → 예약 완료, 8일째 → 「픽업은 오늘부터 7일 이내로만 예약할 수 있습니다.」) | 문제 3 · RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten (1개, 10개 → 예약 완료, 0개, 11개 → 「한 번에 1~10개까지 예약할 수 있습니다.」) | 문제 3 · RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new` · `reservations/models.py:DailyCapacity` | T-PICKUP-006-FUNC-001 → test_rp6_same_time_reservations_over_daily_limit (한도 12개, 같은 시각에 10개가 있을 때 2개 → 예약 완료, 같은 조건에서 3개 → 「남은 수량 2개」 안내로 거절) | 문제 3 · RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` | T-PICKUP-007-FUNC-001 → test_prio_only_highest_priority_message_shown (수량 11개 + 8일째 + 07:59 → 수량 안내 하나만) | 문제 3 · PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new` · `reservations/models.py:PickupSetting.closed_weekday` | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_and_other_days_accepted (월요일 12-07 11:00 2개 → 「선택한 날(월요일)은 본점 휴무일입니다.」 저장 0건, 일요일 12-06 11:00 2개 → 예약 완료) | 문제 3 · C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new` · `reservations/models.py:DailyCapacity` · `reservations/models.py:Reservation` | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_all_times_of_the_day (한도 12개, 같은 날 11:00에 10개가 있을 때 12:00에 3개 → 「선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).」, 12:00에 2개 → 예약 완료) | 문제 3 · C2 |

- 「예약 현황」 표(`reservations/status.py:daily_status` · `templates/reservations/_status.html`)는 이 수정의 영향을 받는데 「지킬 기능」 표에 없다. 3단계에서 지킬 기능으로 더할지 정한 뒤 번호를 붙인다(아직 행을 만들지 않았다).
