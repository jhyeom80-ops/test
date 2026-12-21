# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

코드는 고치지 않았다. 문제 3 담당 서브에이전트(`analyze-cause` 절차)가 분석하고 메인 대화가 이 메모에 옮겨 적었다. 근거 숫자: `harness/CONTRACT-3.md` 「재현」 표 · `harness/results/3/measure-repro.json`.

## 결론

두 증상은 **서로 다른 두 원인**이다. 둘 다 `reservations/views.py`의 `reservation_new` 안에 있고 고칠 파일은 1개다.

## 1. 요청이 지나가는 길

- `bakery/urls.py:5` → `reservations/urls.py:8`(`new/` → `views.reservation_new`)
- `reservations/views.py:18-27` GET이면 폼과 `daily_status()`(`status.py:15-40`)를 그린다. `:29-39` POST 입력 해석. `:41-44` 현재 시각 · 픽업 시각(`make_aware`, 서울) · 설정.
- `:47-70` 규칙 판단 `if/elif` 사슬: RP5(47) → RP4(49) → **RP1 휴무(51)** → RP2(58) → RP3(60) → **RP6 한도(63-70)**. 사슬 순서가 제약 1의 우선순위다.
- `:72-84` 거절이면 메시지만 렌더, 통과면 `Reservation` 1건 + `Notification` 1건을 저장하고 `done.html`.
- 템플릿(`templates/reservations/new.html` · `done.html` · `_status.html`)에는 휴무 · 한도 판단이 없다. 모델: `models.py:14` `closed_weekday`(도움말 「0=월 … 6=일」), `:21-29` `DailyCapacity`, `:32-41` `Reservation`.
- 값: `seeding.py:11-13` 본점(8시~20시, 휴무 0=월요일), `:23` 본점 호두 깜빠뉴 한도 12. `bakery/settings.py:59,61` 서울 시간대 · `USE_TZ`, `:72-76` `RESERVATION_*`.

## 2. 원인 1 — 휴무 요일 (`reservations/views.py:51`)

`int(pickup_date.strftime("%w")) == setting.closed_weekday`

- `%w`는 0=**일요일** … 6=토요일이다. `closed_weekday`는 0=**월요일** … 6=일요일이다(`models.py:14` · `seeding.py:11` · 규칙 RP1). 번호 체계가 달라 한 칸 어긋난다.
- 월요일 12-07 → `%w`=1, 본점 휴무 0 → 다르다 → 휴무로 안 걸림 → 나머지 규칙 통과 → 「예약 완료: 확인 번호 P00001」(재현 표와 일치).
- 일요일 12-06 → `%w`=0 == 0 → 거절. 안내 글자는 `views.py:52`의 `WEEKDAYS[setting.closed_weekday]` = `WEEKDAYS[0]` = 「월」이라 「선택한 날(월요일)은 본점 휴무일입니다.」(재현 표와 일치).
- 다른 매장도 같은 식으로 어긋난다. 예: 판교점 휴무 1(화요일)이면 월요일이 「화요일 휴무」로 거절되고 화요일은 받아진다(`seeding.py:16`). 코드로 계산한 값이며 직접 돌려 보지는 않았다 — 추측.

## 3. 원인 2 — 하루 한도 (`reservations/views.py:65-68`)

`Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)` — **시각까지 같은** 예약만 더한다. 규칙 RP6은 **같은 날**의 합계다.

- 12-02 11:00에 10개가 있고 12-02 12:00에 3개를 요청하면, 필터는 12:00 정각만 찾아 `already = 0`, 0 + 3 ≤ 12라 받아진다(재현 C2 첫 줄과 일치). 규칙대로면 10 + 3 = 13 > 12라 「남은 수량 2개」로 거절한다.
- 같은 시각 11:00에 3개를 넣으면 `already = 10`, 13 > 12라 거절된다. 시각이 같을 때만 한도가 작동하고, 「같은 날 20개」가 이렇게 생긴다.
- 한도를 딱 채우는 경우(10 + 2) · 다른 날 예약(12-03 11:00 10개 + 12-02 12:00 10개)은 한도를 아예 세지 않아도 「예약 완료」라 맞게 보인다(재현 표의 「같음」 두 줄과 같은 설명).

## 4. 한 원인인가, 다른 원인인가

**다른 원인이다.**

1. 어긋난 값이 다르다. 휴무는 요일 번호 체계(`%w` 대 0=월), 한도는 비교 키(시각 정확히 같음 대 같은 날).
2. 서로의 입력에 영향이 없다. 휴무 판정은 `pickup_date`와 `closed_weekday`만, 한도 판정은 매장 · 상품 · `pickup_at` · 저장된 예약만 쓴다(`views.py:51` 대 `:65-68`).
3. 하나만 고쳐도 다른 하나는 그대로다. 휴무만 고쳐도 한도 초과는 받아지고, 한도만 고쳐도 월요일은 받아진다. 같은 파일 · 같은 함수 안의 서로 독립된 두 줄이라 파일은 한 개다.

공통점은 둘 다 「날짜」를 다루는데 달력 기준이 맞지 않는다는 것인데, 이는 의도 추측이고 근거 문서는 없다 — 추측.

### 버린 후보

| 후보 | 버린 이유 |
|---|---|
| seed의 `closed_weekday` 값이 틀렸다 | 규칙 RP1 · `models.py:14` · `seeding.py:11`이 모두 0=월요일이고 본점=월요일 휴무로 일치한다. 값을 바꾸면 다른 매장이 어긋나고, 한도 초과는 설명하지 못한다. seed는 고치지 않는다. |
| 시간대(UTC/서울)로 날짜가 하루 밀린다 | `views.py:42`의 `make_aware`는 서울 시각이고 `views.py:51`은 입력 날짜만 본다. 밀리면 월요일이 일요일 값이 되어 거절되므로 「월요일이 받아진다」와 맞지 않는다. |
| `status.py`(예약 현황)가 한도를 판단한다 | `status.py:3-4`에 판단하지 않는다고 적혀 있고 `views.py:63-70`은 `status`를 쓰지 않는다. 화면 표시 전용이다. |
| `DailyCapacity` 한도 조회가 틀렸다 | `views.py:63-64`는 (매장, 상품)으로 조회하고 본점 호두는 12다. 한도 값은 맞고 합계가 틀리다. |

## 5. 어떻게 고칠까 — 두 방법 비교

문구 · 숫자 · `if/elif` 순서(제약 1~3)를 바꾸는 방법은 처음부터 뺐다.

| 항목 | A. `views.py` 안에서 비교 방식 수정(추천) | B. 대안 |
|---|---|---|
| 휴무(C1) | `pickup_date.weekday()`(0=월)로 비교 | `%w`를 유지하고 `(int(%w)+6) % 7`로 변환 / seed의 휴무 값을 `%w` 체계로 바꿈(seed 금지 · RP1과 충돌) |
| 한도(C2) | 합계 필터를 그날 00:00~다음 날 00:00(서울)의 `pickup_at__gte` / `__lt` 범위로 | `status.daily_status()` 합계를 재사용 / `pickup_at__date=pickup_date` |
| 바꾸는 파일 | `reservations/views.py` 1개 | 변환 방식도 1개, 재사용 방식은 `views.py` + `status.py` 2개 |
| 규칙 구현 위치 | `views.py` 한 곳 | `status` 재사용은 표시용 코드에 규칙 판단이 섞여 두 곳이 된다 |
| 위험 | 다음 날 경계를 aware로 만들어야 한다 | `__date`가 SQLite + 시간대에서 도는지 확인하지 못했다(추측), 변환은 의미가 헷갈린다 |

**추천 A.** 파일 1개, 화면 값 그대로, 규칙이 한 곳에 남는다.

## 6. 수정 파일 · 영향 범위

- 수정 파일: `reservations/views.py`
- 건드리지 않을 파일: `reservations/models.py` · `reservations/status.py` · `reservations/seeding.py` · `reservations/urls.py` · `templates/reservations/` · `bakery/settings.py` · `bakery/diagnostics.py` · `docs/` · `harness/` · `catalog/` · 문제 2의 파일
- 함께 영향받는 화면: 픽업 예약 `/reservations/new/` 한 화면(바꿀 코드를 쓰는 곳은 `reservations/urls.py:8` → `reservation_new`). 접수 결과(`done.html`)와 화면 아래 「예약 현황」 표(`status.py`는 별도 계산이라 코드는 안 바뀌지만 앞으로 쌓이는 예약이 달라진다)가 따라 달라진다.
- 영향 범위 표: `harness/CONTRACT-3.md` 「영향 범위」(5행)

## 7. 알림 · 추측

- 「예약 현황」 표(`reservations/status.py`)는 영향을 받는 기능인데 `notes/keep-3.md`와 CONTRACT 「지킬 기능」 표에 없다. 코드는 안 바뀌어도 수정 뒤 보존해야 하므로 3단계에서 지킬 기능으로 더할지 정해야 한다. 이 메모를 쓸 때 매핑(`notes/FEATURE_MAP.md`)에는 행을 더하지 않았다(ID는 지운 뒤 다시 쓸 수 없고, 더하면 번호가 정해진다).
- 추측: `pickup_at__date` 필터가 이 환경(SQLite + Windows tzdata)에서 도는지, 판교점 등 다른 매장의 결과, 두 줄이 같은 달력 기준 착오에서 나왔다는 의도는 확인하지 못했다. 담당은 별도 측정 명령을 돌리지 않았고 이미 있는 측정값으로 설명했다.
