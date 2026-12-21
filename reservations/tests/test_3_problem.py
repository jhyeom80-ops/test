"""문제 3 픽업 예약 — 문제를 재현하는 테스트. 고치기 전에는 실패하는 것이 맞고, 고친 뒤 통과해야 한다.

맞다고 볼 값은 업무 규칙(docs/rules-3.md RP1 · RP6, 결정 테이블 E2 · E3 · E8 · E9)으로 계산한 값이다.
지금 화면 값(월요일 예약 완료 · 한도를 넘긴 예약 완료)을 정답으로 옮기지 않는다.
테스트 이름은 CONTRACT-3.md의 번호로 시작한다: test_c1_… → C1.
공통 조건: 본점 08:00~20:00 · 월요일 휴무, 지금 = 2026-12-01(화) 14:00 서울 시각.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"


def make_shop():
    """본점(08:00~20:00, 월요일 휴무)과 상품 호두 깜빠뉴를 만든다."""
    store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
    make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)
    return store


class PickupProblemTests(TestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    # 경우: 월요일 12-07 11:00 2개 → 「선택한 날(월요일)은 본점 휴무일입니다.」 저장 0건, 일요일 12-06 11:00 2개 → 예약 완료
    def test_c1_closed_weekday_rejected_and_other_days_accepted(self):
        store = make_shop()  # Given: 본점(월요일 휴무), 지금 = 12-01(화) 14:00

        # When: 월요일 12-07 11:00에 2개 예약
        with frozen_now(NOW):
            monday = reserve(self.client, store, SLUG, 2, "2026-12-07", "11:00")

        # Then: 휴무 안내로 거절하고 저장 0건
        self.assertEqual(monday["message"], "선택한 날(월요일)은 본점 휴무일입니다.")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

        # When: 일요일 12-06 11:00에 2개 예약
        with frozen_now(NOW):
            sunday = reserve(self.client, store, SLUG, 2, "2026-12-06", "11:00")

        # Then: 일요일은 휴무가 아니므로 예약 완료 · 예약 1건 · 알림 1건
        self.assertTrue(sunday["ok"], f"일요일 11:00 2개 → {sunday['message']}(기대 예약 완료)")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    # 경우: 한도 12개, 같은 날 11:00에 10개가 있을 때 12:00에 3개 → 「선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).」, 12:00에 2개 → 예약 완료
    def test_c2_daily_limit_counts_all_times_of_the_day(self):
        # Given: 하루 한도 12개
        store = make_shop()
        DailyCapacity.objects.create(store=store, product=product(SLUG), daily_limit=12)
        rows = [(3, False), (2, True)]
        for quantity, accepted in rows:
            with self.subTest(수량=quantity):
                # Given: 12-02(수) 11:00에 이미 10개
                Reservation.objects.all().delete()
                Reservation.objects.create(
                    store=store, product=product(SLUG), quantity=10,
                    pickup_at=at("2026-12-02 11:00"), created_at=at(NOW),
                )

                # When: 같은 날 12:00에 해당 수량 예약
                with frozen_now(NOW):
                    result = reserve(self.client, store, SLUG, quantity, "2026-12-02", "12:00")

                # Then: 10 + 3 = 13은 남은 수량 2개 안내로 거절, 10 + 2 = 12는 받는다
                if accepted:
                    self.assertTrue(result["ok"], f"10 + {quantity} → {result['message']}(기대 예약 완료)")
                    self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 1})
                else:
                    self.assertEqual(result["message"], "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 0})
