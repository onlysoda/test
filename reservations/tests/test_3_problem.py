"""문제 3 재현 테스트 — 휴무 요일(C1)과 하루 한도(C2). 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

맞다고 볼 값은 docs/rules-3.md 로 계산한 값이다(지금 화면의 결과를 정답으로 옮기지 않았다). 형식은 CLAUDE.md 「테스트 표준」을 따른다.
지금 시각은 2026-12-01(화) 14:00(서울)로 고정한다. 본점은 08:00~20:00, 월요일 휴무이고 호두 깜빠뉴 하루 한도는 12개다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일 14:00 (서울)

DONE = "예약 완료"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."  # (RP1)
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."  # 한도 12 − 이미 10 (RP6)


def shown(result):
    """화면 결과 문구. 접수는 「예약 완료: 확인 번호 P…」에서 앞의 「예약 완료」만, 거절은 안내 글자 그대로."""
    return DONE if result["message"].startswith(DONE) else result["message"]


def make_walnut(category, store, limit=12):
    """호두 깜빠뉴 하나와 그 매장의 하루 한도(제공 도구에 없는 일)."""
    product = make_product("호두 깜빠뉴", category)
    DailyCapacity.objects.create(store=store, product=product, daily_limit=limit)
    return product


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.category = make_category("빵", "bread")

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_and_other_days_accepted(self):
        # 12-07(월, 휴무) → 거절 · 저장 0건 / 12-06(일, 휴무 아님) → 예약 완료 · 저장 1건(앞 줄이 거절이라 누적 1건)
        for pickup_date, expected, saved in (("2026-12-07", MSG_CLOSED, 0), ("2026-12-06", DONE, 1)):  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(pickup_date=pickup_date):
                # Given
                product = make_walnut(self.category, self.store)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, 2, pickup_date, "11:00")
                # Then
                self.assertEqual(shown(result), expected, f"{pickup_date} 11:00 2개(본점 월요일 휴무): 기대 「{expected}」, 화면 「{result['message']}」")
                self.assertEqual(saved_counts()["reservations"], saved, f"{pickup_date} 11:00 뒤 저장된 예약(누적): 기대 {saved}건")

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_all_times_of_the_day(self):
        # 12-02 11:00에 10개가 이미 있을 때 12:00에 3개(10 + 3 > 12) → 남은 수량 2개 안내 / 2개(10 + 2 = 12) → 예약 완료
        for quantity, expected in ((3, MSG_OVER_2), (2, DONE)):  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(quantity=quantity):
                # Given
                product = make_walnut(self.category, self.store, limit=12)
                with frozen_now(NOW):
                    prior = reserve(self.client, self.store, product.slug, 10, "2026-12-02", "11:00")
                self.assertEqual(shown(prior), DONE, f"먼저 있던 예약(12-02 11:00 10개): 화면 「{prior['message']}」")
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, quantity, "2026-12-02", "12:00")
                # Then
                self.assertEqual(shown(result), expected, f"12-02 12:00에 {quantity}개(먼저 11:00 10개, 한도 12개): 기대 「{expected}」, 화면 「{result['message']}」")
