"""문제 3 픽업 예약 — 지킬 기능(회귀 테스트). 고치기 전과 고친 뒤 모두 통과해야 한다.

맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다(harness/CONTRACT-3.md 「지킬 기능」 표).
테스트는 화면의 안내 글자 · 저장된 예약 수 · 알림 수만 확인한다(구현은 보지 않는다).
테스트 이름은 CONTRACT-3.md의 번호로 시작한다: test_rp3_… → RP3.
공통 조건: 본점 08:00~20:00 · 월요일 휴무, 지금 = 2026-12-01(화) 14:00 서울 시각.
픽업 날짜는 화~토요일로 잡는다(월요일 · 일요일은 재현 테스트 C1이 맡는다).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료: 확인 번호 P"
OUT_OF_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
TOO_SOON = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
TOO_FAR = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
BAD_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."


def make_shop():
    """본점(08:00~20:00, 월요일 휴무)과 상품 호두 깜빠뉴를 만든다."""
    store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
    make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)
    return store


class PickupFeatureTests(TestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    # 경우: 수요일 11:00, 2개 → 「예약 완료」, 예약 1건, 알림 1건
    def test_ok_valid_reservation_saved_with_notification(self):
        # Given: 본점, 지금 = 12-01(화) 14:00
        store = make_shop()

        # When: 12-02(수) 11:00에 2개 예약
        with frozen_now(NOW):
            result = reserve(self.client, store, SLUG, 2, "2026-12-02", "11:00")

        # Then: 예약 완료 안내, 예약 1건 · 알림 1건
        self.assertTrue(result["ok"], f"수요일 11:00 2개 → {result['message']}(기대 「예약 완료」)")
        self.assertTrue(result["message"].startswith(DONE), result["message"])
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    # 경우: 19:30 → 예약 완료, 19:31 → 「픽업 시각은 08:00~19:30 사이여야 합니다.」, 08:00 → 예약 완료, 07:59 → 같은 안내로 거절
    def test_rp2_pickup_time_within_hours_until_30_min_before_close(self):
        store = make_shop()  # Given: 본점(08:00~20:00 → 마지막 픽업 19:30)
        rows = [("19:30", True), ("19:31", False), ("08:00", True), ("07:59", False)]
        for pickup_time, accepted in rows:  # 데이터셋 한 줄 = 한 행
            with self.subTest(픽업_시각=pickup_time):
                Reservation.objects.all().delete()  # 행마다 저장된 예약 없이 시작

                # When: 12-02(수) 해당 시각에 2개 예약
                with frozen_now(NOW):
                    result = reserve(self.client, store, SLUG, 2, "2026-12-02", pickup_time)

                # Then: 받으면 예약 완료 · 1건, 거절이면 안내 글자 · 저장 0건
                if accepted:
                    self.assertTrue(result["ok"], f"{pickup_time} → {result['message']}(기대 예약 완료)")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], OUT_OF_HOURS)
                    self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    # 경우: 지금이 14:00일 때 16:00 → 예약 완료, 지금이 14:00일 때 15:59 → 「픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다.」
    def test_rp3_pickup_from_two_hours_after_now(self):
        store = make_shop()  # Given: 지금 = 12-01(화) 14:00
        rows = [("16:00", True), ("15:59", False)]
        for pickup_time, accepted in rows:
            with self.subTest(픽업_시각=pickup_time):
                Reservation.objects.all().delete()

                # When: 오늘(12-01) 해당 시각에 2개 예약
                with frozen_now(NOW):
                    result = reserve(self.client, store, SLUG, 2, "2026-12-01", pickup_time)

                # Then
                if accepted:
                    self.assertTrue(result["ok"], f"16:00 → {result['message']}(기대 예약 완료)")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], TOO_SOON)
                    self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    # 경우: 7일째 → 예약 완료, 8일째 → 「픽업은 오늘부터 7일 이내로만 예약할 수 있습니다.」
    def test_rp4_pickup_date_within_seven_days(self):
        store = make_shop()  # Given: 지금 = 12-01(화) 14:00 → 7일째 12-08(화), 8일째 12-09(수)
        rows = [("2026-12-08", True), ("2026-12-09", False)]
        for pickup_date, accepted in rows:
            with self.subTest(픽업_날짜=pickup_date):
                Reservation.objects.all().delete()

                # When: 해당 날짜 11:00에 2개 예약
                with frozen_now(NOW):
                    result = reserve(self.client, store, SLUG, 2, pickup_date, "11:00")

                # Then
                if accepted:
                    self.assertTrue(result["ok"], f"7일째 → {result['message']}(기대 예약 완료)")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], TOO_FAR)
                    self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    # 경우: 1개, 10개 → 예약 완료, 0개, 11개 → 「한 번에 1~10개까지 예약할 수 있습니다.」
    def test_rp5_quantity_one_to_ten(self):
        store = make_shop()  # Given
        rows = [(1, True), (10, True), (0, False), (11, False)]
        for quantity, accepted in rows:
            with self.subTest(수량=quantity):
                Reservation.objects.all().delete()

                # When: 12-02(수) 11:00에 해당 수량 예약
                with frozen_now(NOW):
                    result = reserve(self.client, store, SLUG, quantity, "2026-12-02", "11:00")

                # Then
                if accepted:
                    self.assertTrue(result["ok"], f"{quantity}개 → {result['message']}(기대 예약 완료)")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], BAD_QUANTITY)
                    self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    # 경우: 한도 12개, 같은 시각에 10개가 있을 때 2개 → 예약 완료, 같은 조건에서 3개 → 「남은 수량 2개」 안내로 거절
    def test_rp6_same_time_reservations_over_daily_limit(self):
        # Given: 하루 한도 12개
        store = make_shop()
        DailyCapacity.objects.create(store=store, product=product(SLUG), daily_limit=12)
        rows = [(2, True), (3, False)]
        for quantity, accepted in rows:
            with self.subTest(수량=quantity):
                # Given: 12-02(수) 11:00에 이미 10개
                Reservation.objects.all().delete()
                Reservation.objects.create(
                    store=store, product=product(SLUG), quantity=10,
                    pickup_at=at("2026-12-02 11:00"), created_at=at(NOW),
                )

                # When: 같은 12-02 11:00에 해당 수량 예약
                with frozen_now(NOW):
                    result = reserve(self.client, store, SLUG, quantity, "2026-12-02", "11:00")

                # Then: 10 + 2 = 12는 받고, 10 + 3 = 13은 남은 수량 2개 안내
                if accepted:
                    self.assertTrue(result["ok"], f"10 + {quantity} → {result['message']}(기대 예약 완료)")
                    self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 1})
                else:
                    self.assertEqual(result["message"], "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 0})

    # 기능: 여러 규칙을 함께 어겨도 안내는 우선순위가 가장 높은 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    # 경우: 수량 11개 + 8일째 + 07:59 → 수량 안내 하나만
    def test_prio_only_highest_priority_message_shown(self):
        # Given: 본점, 지금 = 12-01(화) 14:00
        store = make_shop()

        # When: 수량 11개(RP5) + 8일째 12-09(RP4) + 07:59(RP2)를 한꺼번에 어긴 예약
        with frozen_now(NOW):
            result = reserve(self.client, store, SLUG, 11, "2026-12-09", "07:59")

        # Then: 수량 안내 하나만 보이고 저장 0건
        self.assertEqual(result["message"], BAD_QUANTITY)
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})
