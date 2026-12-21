# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 문제 2 담당 서브에이전트(`analyze-cause` 절차)가 분석하고 메인 대화가 이 메모에 옮겨 적었다. 근거 숫자: `harness/CONTRACT-2.md` 「재현」 표 · `harness/results/2/measure-repro.json`.
읽은 곳: `catalog/urls.py` · `catalog/views.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `bakery/settings.py` · `templates/catalog/{product_list,product_detail,cart,order_complete}.html` · `templates/base.html` · `templates/partials/header_extra.html`.

## 1. 요청이 지나가는 길

- 목록: `catalog/urls.py:9` → `catalog/views.py:27` `product_list`. 가격은 템플릿 필터로 계산한다(`templates/catalog/product_list.html:22` `product.price|member_price:member_tier`).
- 상세: `catalog/urls.py:10` → `catalog/shop_views.py:14-28` `product_detail`.
- 장바구니: `catalog/urls.py:12` → `catalog/shop_views.py:59-75` `cart_view`(`templates/catalog/cart.html:13 · 15 · 20`).
- 주문: `catalog/urls.py:15` → `catalog/shop_views.py:78-101` `order_create`, 주문 완료 `:16` → `:104-106`(저장된 값을 보여 줄 뿐 계산하지 않는다, `order_complete.html:12 · 19`).
- 배너: `templates/base.html:57` → `templates/partials/header_extra.html:11`. 컨텍스트: `catalog/context_processors.py:6-13`(`bakery/settings.py:43`에 등록). 설정: `bakery/settings.py:69` `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}`.

## 2. 원인 — 화면마다 회원가 계산이 따로 있다

정가 4,350원(호두 깜빠뉴), 골드 10%일 때 코드에서 읽은 대로 계산한 값이다.

| 화면 | 코드 | 계산 | 값 |
|---|---|---|---|
| 상세 | `shop_views.py:17-19`(설정을 읽는다) | 4,350 × 90 // 100 = 3,915 → 3,915 − 3,915 % 10 | **3,910** |
| 목록 | `templatetags/member.py:16-18`(같은 식) | 같음 | 3,910 |
| 장바구니 | `shop_views.py:68-70`(설정을 읽지 않고 0.9를 직접 적음) | `Decimal(4350 × 0.9 = 3915.0).quantize(Decimal("1E1"), ROUND_HALF_UP)` — 일의 자리 5를 올림 | **3,920**, 합계 3,920 × 2 = 7,840 |
| 주문 | `shop_views.py:92`(0.9를 직접 적음) | `int(3915.0) // 10 * 10` — 버림 | 3,910, 합계 7,820 |
| 배너 | `header_extra.html:11` | 문구에 「10%」를 직접 적음 | 「골드 회원 10% 할인」 |

**원인**: 회원가 계산이 화면마다 따로 있고, 장바구니만 규칙(P2: 10원 미만 버림)과 다른 반올림(`ROUND_HALF_UP`)을 쓴다. 3,915에서 상세는 버려 3,910, 장바구니는 올려 3,920이 된다. 사용자가 본 두 금액(상세 3,910 · 장바구니 3,920)이 모두 이 계산으로 나오고, 주문 7,820(합계)과 목록 3,910도 설명된다. 장바구니 · 주문 · 배너는 설정을 읽지 않고 0.9 · 「10%」를 직접 적어서, 할인율을 15%로 덮어쓰면 목록 · 상세(3,690)만 따라가고 장바구니 3,920 · 주문 3,910 · 배너 10%는 그대로다(측정 출력의 반영 2/5와 일치).

식이 같은 상세 · 목록을 한 벌로 세면 계산이 세 벌(상세·목록 / 장바구니 / 주문)이고, 따로 세면 네 벌이다(`CONTRACT-2.md`는 세 벌로 적었다).

### 버린 후보

- 「상세가 틀렸다」 — 규칙 P2의 예시(3,915 → 3,910)와 같다.
- 「주문이 장바구니와 달라 합계가 어긋난다」 — 주문은 규칙대로 3,910이라 원인이 아니라 결과 쪽이고 틀린 것은 장바구니다.
- 「부동소수점 오차(0.9)」 — 3,915.0이 정확히 나와 오차가 아니라 반올림 방식이 원인이다(측정값 3,920과 맞는다. 값이 정확히 3,915.0이라는 점은 측정값에서 역산한 것이며 직접 실행해 보지는 않았다 — 추측).
- 템플릿 · 모델 — `product_detail` · `cart` · `order_complete` 템플릿은 `|won`으로 값만 표시하고, 모델(`Order` · `OrderLine`)은 값을 저장만 한다. 계산하는 곳이 아니다.

## 3. 할인율을 15%로 바꾸려면 지금 코드로 몇 곳을 고치나

- 설정 1곳: `bakery/settings.py:69`(운영팀 몫, 제약 3).
- 코드 3곳(설정을 따르지 않음): `catalog/shop_views.py:70`(장바구니 0.9) · `catalog/shop_views.py:92`(주문 0.9) · `templates/partials/header_extra.html:11`(배너 「10%」).
- 합계 **4곳**(설정 1 + 코드 3). 이미 설정을 따르는 `shop_views.py:17` · `templatetags/member.py:16`은 고칠 필요가 없지만 같은 식이 복사되어 있다(규칙 구현 중복 2벌).

## 4. 어떻게 고칠까 — 두 방법 비교

제약 1~4(업무 규칙 `docs/rules-2.md`)가 허용하는 범위 안에서 비교했다.

| | A. 계산을 한 곳으로 모은다(추천) | B. 뷰 안에서 장바구니 · 주문 식만 상세와 같게 복사 |
|---|---|---|
| 바꾸는 파일 | 5개: `catalog/pricing.py`(새) · `shop_views.py` · `templatetags/member.py` · `context_processors.py` · `header_extra.html` | 3개: `shop_views.py` · `context_processors.py` · `header_extra.html` |
| 화면 값 | 그대로(형식 유지) | 그대로 |
| 규칙 구현 | 한 곳(`pricing.py`) | 뷰 3곳 + 필터 1곳으로 복사 |
| 설정 참조 | 1곳(재현 G2 통과) | 2곳 이상(G2 실패) |
| 위험 | 새 파일 추가, import 연결 | 같은 버그가 다시 생길 수 있다 |

**추천 A.** 배너는 컨텍스트 프로세서가 할인율을 넘기고 템플릿은 `{{ 할인율 }}`만 쓴다(제약 2: 템플릿에 숫자를 적지 않는다). 설정 값은 건드리지 않는다(제약 3). `harness/problems/p2_member_price.py:26-27`의 `APP_CODE` 목록에 `catalog/pricing.py`가 이미 있어 A의 파일 위치와 맞는다(읽기만 했다).

## 5. 수정 파일 · 영향 범위

- 수정 파일: `catalog/pricing.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py` · `catalog/models.py` · `catalog/urls.py` · `catalog/views.py` · `templates/catalog/` 의 네 템플릿 · 테스트 · `harness/` · `docs/` · seed
- 함께 영향받는 화면: 목록 회원가 칸 · 상세 회원가 · 장바구니 · 주문 완료가 같은 함수를 쓴다. 컨텍스트 프로세서와 헤더 템플릿은 모든 화면(`base.html:57`)이 실행하므로 모든 화면의 헤더 배너와 일반 등급 화면도 영향을 받는다.
- 영향 범위 표: `harness/CONTRACT-2.md` 「영향 범위」(7행)

## 6. 알림 · 추측

- 지킬 기능 체크리스트(`notes/keep-2.md`)에는 F-PRICING-001(P1)뿐이다. 영향받는 P2 · P3 · P4, 목록 회원가 칸, 주문 완료 금액, 일반 등급 장바구니 · 주문의 정가는 3단계(테스트)에서 ★ 줄로 더해야 한다(`CONTRACT-2.md` 「지킬 기능」 표에는 P1~P4가 이미 있다).
- 추측: 0.9를 float로 곱한 값이 정확히 3,915.0이라는 점과 `Decimal.quantize` 동작은 코드를 실행하지 않고 측정값과의 일치로 본 것이다. 주문 완료 화면은 템플릿 검색과 뷰 `:104-106`만 읽었다.
- 담당 보고에 문제 3의 세션 · 헤더 사용 여부는 읽지 않아 추측이라고 되어 있었다. 헤더 사용은 메인 대화가 확인했다(`templates/reservations/new.html:1` · `done.html:1`이 `base.html`을 이어받는다).
