# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

코드는 고치지 않았다. 읽은 곳: `catalog/urls.py` · `catalog/views.py` · `templates/catalog/product_list.html` · `catalog/models.py` · `catalog/shop_views.py` · `catalog/context_processors.py`.
근거 숫자: `harness/CONTRACT-1.md` 「재현」 표 · 디버그 바 「쿼리 패턴별로 보기」(`?category=cake&sql=1`).

## 1. 요청이 지나가는 길

1. `catalog/urls.py:9` — `products/` → `views.product_list`
2. `catalog/views.py:27-40` — 판매 중인 상품(`is_active=True`, R1)을 종류 순서 · 이름순(R2)으로 고른 `QuerySet`을 만들고 `?category=`가 있으면 그 종류로 거른다. 종류 필터용 `category_nav()`(쿼리 1번)와 함께 템플릿에 넘긴다. 상품마다 붙이는 값은 하나도 미리 읽어 오지 않는다(`select_related` · `prefetch_related` · `annotate` 없음).
3. `templates/catalog/product_list.html:17-31` — 상품마다 한 줄을 그린다. 줄마다 아래 값을 **그때그때** 읽는다.
4. `catalog/models.py:40-72` — 템플릿이 부르는 속성 세 개가 각각 DB를 다시 부른다.

## 2. 왜 느린가 — 상품 1개당 쿼리 5개

| 템플릿 (줄) | 읽는 곳 | 나가는 쿼리 | 상품당 |
|---|---|---|---|
| `product_list.html:20` `product.category.name` | `Product.category` (FK, 미리 읽지 않음) | 종류 조회 | 1 |
| `product_list.html:23` `product.ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` | 재료 조회 | 1 |
| `product_list.html:24` `product.stock_total` | `models.py:62` `self.stocks.filter(store__is_open=True).aggregate(Sum)` | 재고 합계 | 1 |
| `product_list.html:27` `product.rating_summary` 두 번 (`== '리뷰 없음'` 비교 + 표시) | `models.py:68` `self.reviews.filter(is_hidden=False).aggregate(...)` — 부를 때마다 실행 | 별점 합계 | 2 |
| | | | **5** |

상품과 무관하게 한 번씩 나가는 쿼리는 `category_nav()` 1개, 상품 목록 본체 1개, `?category=`가 있으면 그 종류를 slug로 찾는 1개(`views.py:33`)다. `{{ products|length }}`(`product_list.html:5`)가 `QuerySet`을 한 번 채우고 `for`가 그 결과를 다시 쓰므로 목록 본체는 한 번만 나간다.

### 코드로 계산한 쿼리 수와 잰 숫자

| 목록 | 계산 | 코드로 계산한 값 | 잰 값 | 맞나 |
|---|---|---|---|---|
| 케이크 (20개, `?category=cake`) | 5 × 20 + 3 (목록 · 종류 조회 · 종류 필터) | 103 | 103 | 맞다 |
| 식빵·하드빵 (120개) | 5 × 120 + 3 | 603 | 603 | 맞다 |
| 전체 (600개, 종류 선택 없음) | 5 × 600 + 2 (목록 · 종류 필터) | 3,002 | 3,002 | 맞다 |

「쿼리 ÷ 상품」이 5.15 · 5.03 · 5.00으로 다르고 전체만 고정분이 2인 이유(앞서 남긴 질문)가 이것이다: 종류를 고르면 `views.py:33`의 종류 조회 1개가 더 나간다.
디버그 바 패턴과도 맞는다(케이크): 별점 40번(= 20개 × 2번), 종류 20번, 재료 20번, 재고 20번, 그 밖 1번씩 3개.

**원인**: 상품마다 달라지는 값(종류 이름 · 재료 · 재고 합 · 별점)을 상품 한 줄을 그릴 때마다 따로 DB에서 읽는다(N+1). 별점은 템플릿이 같은 속성을 두 번 불러서 두 번 읽는다. 시간(141.6 → 811.8 → 3,890ms)도 같은 비율로 는다.

## 3. 어떻게 고칠까 — 두 방법 비교

화면에 보이는 값(R1~R7)을 그대로 두고 쿼리를 상품 수와 무관하게 만든다. 제약 1(페이지를 나누지 않는다)과 제약 2(화면 결과를 저장해 두지 않는다)가 막으므로 **페이지 나누기와 캐시는 후보가 아니다**. 둘 다 요청마다 새로 읽는다(R7).

| | 방법 A — 뷰에서 미리 읽고(`select_related` · `prefetch_related`), 모델 속성은 읽어 둔 값으로 계산 | 방법 B — 뷰에서 합계를 `annotate`(서브쿼리)로 한 번에 구하고, 템플릿이 그 값을 읽음 |
|---|---|---|
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` (2개) | `catalog/views.py` · `templates/catalog/product_list.html` (2개). 별점 반올림과 「외 N개」 문장은 뷰나 새 필터에 다시 만들어야 하므로 필터 파일이 늘 수 있다(3개) |
| 템플릿 | 그대로 | 열 칸의 식을 전부 바꿈 |
| R3 · R4 · R5 규칙 코드 | 한 곳(`models.py`)에 그대로 | 목록용 사본이 따로 생김(상세는 `rating_summary`를 계속 써서 R5 코드가 둘이 된다) |
| 위험 | `rating_summary`를 상세도 쓴다 — 상세에서 숨김 리뷰가 새면 R5가 깨진다 | 재고 합과 리뷰 합을 한 쿼리에서 이으면 행이 곱해져 합계가 틀린다(서브쿼리로 풀어야 한다). R5 반올림을 다시 구현해야 한다 |
| 쿼리 수 | 전체 5개 · 케이크 6개 (아래) | 비슷하다 |

### 추천: 방법 A

- 바꾸는 파일이 같거나(2개) 더 적다. 템플릿을 건드리지 않으므로 화면 값의 형식(「달걀, 밀가루, 버터 외 2개」 · 「4.3 (4)」 · 「품절」)이 만들어지는 코드는 그대로다. 규칙 코드가 `models.py` 한 곳에만 남아 상세와 목록이 같은 R5를 쓴다.
- 방법: `views.py`의 `product_list`에서 `select_related("category")`, 재료 · 재고(`store`까지) · 리뷰를 `prefetch_related`로 한 번에 읽는다. `models.py`의 세 속성은 `.order_by()` · `.filter()` · `.aggregate()`(읽어 둔 값을 무시하고 DB를 다시 부른다)를 `.all()`을 읽어 파이썬에서 거르고 계산하는 식으로 바꾼다.
  - 재료: 이름 가나다순 정렬을 파이썬에서 한다(규칙은 그대로, 3개 · 「외 N개」).
  - 재고: `store.is_open`인 것만 더한다(R4).
  - 별점: 숨김이 아닌 리뷰만 모아 같은 `ROUND_HALF_UP`으로 계산한다(R5). 상세에서도 같은 값이 나와야 한다.
- 고친 뒤 쿼리: 전체 목록 = 종류 필터 1 + 상품 1 + 재료 1 + 재고 1(매장 포함) + 리뷰 1 = **5개**, 케이크 = 종류 조회 1 더해 **6개**. 상품 5개일 때와 25개일 때 같고(증가 0) 8개 이하라서 G1을 만족한다(계산이며 고친 뒤 `check.py 1`로 확인한다).
- 매 요청마다 읽으므로 R7(바뀐 재고 · 리뷰가 다음 요청에 바로 보인다)과 제약 2를 지킨다.

### 알아 둘 위험(추측 포함)

- `prefetch_related`는 상품 600개의 `id`를 `IN (...)`에 넣는다. 지금 데이터(600개)는 SQLite의 변수 수 제한보다 작은 것으로 보지만, 상품이 훨씬 늘면 제한에 걸릴 수 있다(SQLite 버전별 제한은 확인하지 않았다 — 추측).
- 모델 속성이 읽어 둔 값을 쓰도록 바뀌므로, 읽어 두지 않은 곳(상세 `product_detail.html:21`)에서도 같은 값이 나오는지 테스트가 지켜야 한다.

## 4. 영향 범위

바꿀 코드를 쓰는 곳을 검색해(`grep`) 찾았다.

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `views.py:product_list` | `catalog/urls.py:9`(이 뷰만 연결) → `product_list.html` 전체 | 상품 목록(판매 중인 상품만 · 종류 순서 · 가나다순 · 종류 필터 · 개수 표시) |
| `Product.ingredient_names` | `product_list.html:23` 한 곳(상세는 `shop_views.py:24`의 `ingredients`를 따로 써서 이 속성을 안 쓴다) | 목록의 주요 재료 칸 |
| `Product.stock_total` | `product_list.html:24` 한 곳(상세는 `shop_views.py:25`의 `open_stocks`를 따로 쓴다) | 목록의 재고 칸 · 품절 표시 |
| `Product.rating_summary` | `product_list.html:27`(두 번) · **`product_detail.html:21`** | 목록의 별점 칸 · **상품 상세의 리뷰 머리 별점** |
| `product.category.name`(미리 읽기) | `product_list.html:20` | 목록의 종류 칸(상세는 `shop_views.py`에서 따로 읽어 영향 없음) |

- 함께 영향받는 화면은 **상품 상세 `/products/<slug>/`** 하나다(`rating_summary`를 같이 쓴다).
- 영향 없음(코드로 확인): 회원가 칸(`product_list.html:22`은 `product.price`만 읽는다 — 요청 2), 장바구니 · 주문(`shop_views.py`가 이 세 속성을 쓰지 않는다), 픽업 예약(`reservations/views.py`는 자기 쿼리로 `category`만 읽는다), 홈(`category_nav()`는 안 바꾼다), `harness` · `catalog/tests` · `reservations` · `notes`에는 이 세 속성을 쓰는 곳이 없다.
- 상품명 링크(R6)는 `product.slug`만 읽어서 방법 A로는 바뀌지 않는다. 그래도 목록 줄 전체를 지키는 테스트에서 함께 본다.

### 수정 파일을 고른 근거 — 쓰는 곳 검색 결과

| 검색어 | 나온 곳 | 뜻 |
|---|---|---|
| `product_list` | `catalog/urls.py:9`(연결) · `catalog/views.py:27`(정의) · `:40`(렌더). 나머지는 주소 링크(`base.html:54` · `home.html:11,13` · `order_complete.html:20` · `product_detail.html:5` · `product_list.html:7,9`) | 이 뷰의 코드를 쓰는 화면은 목록 하나다 → 여기에 미리 읽기를 두면 퍼지지 않는다 |
| `ingredient_names` · `stock_total` · `rating_summary` | 정의 `models.py:52,60,66` / 쓰는 곳 `product_list.html:23,24,27(×2)` · `product_detail.html:21`(별점만) | 재료 · 재고는 목록만, 별점은 목록과 상세가 같이 쓴다 |
| `.ingredients` · `.stocks` · `.reviews` · `Product.objects` | 상품마다 부르는 곳은 `models.py:54,62,68`. 상세는 `shop_views.py:24-26`에서 따로 읽음. `Product.objects`는 `views.py:18,29` · `shop_views.py:62,82` · `reservations/views.py:21,32`에서 씀 | 상품마다 DB를 부르는 코드는 모델의 세 줄뿐이다. 기본 매니저를 바꾸면 위 `Product` 조회가 모두 바뀌므로 뷰에 둔다 |

- `views.py`를 고르는 이유: 목록 `QuerySet`이 만들어지는 곳(`views.py:29`)이고 목록만 쓴다.
- `models.py`를 고르는 이유: 세 속성이 `.order_by()` · `.filter()` · `.aggregate()`를 불러(`models.py:54,62,68`) 미리 읽은 값을 쓰지 않고 새 쿼리를 보낸다. 그래서 뷰만 바꾸면 쿼리가 줄지 않는다. 이 Django 동작은 이 저장소에서 실행해 확인하지 않았다(추측).
- `product_list.html`을 안 고치는 이유: 속성 이름만 부르므로(`:20,23,24,27`) 속성 안쪽이 바뀌어도 그대로 돈다. `product_detail.html`도 같다.
- 참고(읽기만): `harness/problems/p1_product_list.py:18`의 이 문제의 앱 코드 목록은 `views.py` · `models.py` · `product_list.html` 세 파일이다. 추천은 그중 둘만 고친다.

## 5. 지킬 기능 후보 (체크리스트 `notes/keep-1.md`에 더할 것)

지금 체크리스트에는 예시 기능 하나(재고가 없으면 「품절」)뿐이다. 이번 수정의 영향을 받는 기능은 ★로 더해야 한다.

- ★ 판매 중인 상품만 목록에 보인다 (R1) · ★ 종류 순서대로, 같은 종류는 가나다순 (R2)
- ★ 주요 재료는 가나다순 3개까지, 더 있으면 「외 N개」 (R3) — 경계 3개와 4개
- ★ 재고는 영업 중인 매장만 더하고 0이면 「품절」 (R4)
- ★ 별점은 숨김 리뷰를 뺀 평균과 리뷰 수, 없으면 「리뷰 없음」 (R5) — 4.25 → 4.3 경계
- ★ 상품 상세의 리뷰 머리 별점이 목록과 같은 값이다 (R5, 상세)
- ★ 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7)
- 새 기능으로 적을 것: 종류 필터(`?category=`)로 걸러 보기 · 목록의 종류 칸 · 상품명 → 상세 이동 (R6)

## 6. 정리

- 수정 파일: `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/urls.py` · `catalog/context_processors.py` · `catalog/templatetags/` · `catalog/seeding.py` · `bakery/diagnostics.py` · `reservations/` · `docs/` · `harness/` · `catalog/tests/`
- 함께 영향받는 화면: 상품 상세(리뷰 머리 별점)
