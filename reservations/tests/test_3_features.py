"""문제 3 회귀 테스트 — 픽업 예약 화면(/reservations/new/)의 규칙 RP2~RP6 · 안내 우선순위 · 예약 저장 · 「예약 현황」 표.

고치기 전에도 고친 뒤에도 통과해야 한다. 맞다고 볼 값은 docs/rules-3.md 로 계산한 값이다(지금 화면 값을 베끼지 않았다).
데이터는 notes/keep-3.md 의 「정답 데이터셋」대로 만든다. 형식은 CLAUDE.md 「테스트 표준」을 따른다.

- 지금 시각은 모든 테스트에서 2026-12-01(화) 14:00(서울)으로 고정한다. 본점은 08:00~20:00, 월요일 휴무다.
- 픽업 날짜는 화~토로 잡는다. 월요일(휴무) · 일요일은 재현 테스트(test_3_problem.py)의 C1이 맡는다.
  (예외: PRIO의 월요일 두 줄은 휴무 판정보다 앞선 규칙이 먼저 걸리는 입력이라 요일 판단이 결과에 끼지 않는다.)
- 규칙마다 상품을 새로 만든다(호두 깜빠뉴, 본점 하루 한도 12개) — 앞 줄의 예약이 다음 줄에 섞이지 않게.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일 14:00 (서울)

DONE = "예약 완료"
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."  # 20:00 − 30분 = 19:30 (RP2)
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."  # (RP3)
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."  # (RP4)
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."  # (RP5)
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."  # 한도 12 − 이미 10 (RP6)


def shown(result):
    """화면 결과 문구. 접수는 「예약 완료: 확인 번호 P…」에서 앞의 「예약 완료」만, 거절은 안내 글자 그대로."""
    return DONE if result["message"].startswith(DONE) else result["message"]


def make_walnut(category, store, limit=12):
    """호두 깜빠뉴 하나와 그 매장의 하루 한도(제공 도구에 없는 일)."""
    product = make_product("호두 깜빠뉴", category)
    DailyCapacity.objects.create(store=store, product=product, daily_limit=limit)
    return product


def status_rows(client):
    """「예약 현황」 표(GET /reservations/new/)의 줄을 화면 글자 그대로 읽는다(제공 도구에 없는 일)."""
    html = client.get("/reservations/new/").content.decode("utf-8")
    table = re.search(r'id="reservation-status".*?</table>', html, flags=re.S).group(0)
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", table, flags=re.S):
        cells = {k: " ".join(re.sub(r"<[^>]+>", "", v).split()) for k, v in re.findall(r'data-col="(\w+)"[^>]*>(.*?)</td>', tr, flags=re.S)}
        if cells:
            rows.append(cells)
    return rows


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.category = make_category("빵", "bread")

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_accepted_reservation_saves_one_reservation_and_one_notification(self):
        # Given
        product = make_walnut(self.category, self.store)
        # When: 12-02(수) 11:00, 2개
        with frozen_now(NOW):
            result = reserve(self.client, self.store, product.slug, 2, "2026-12-02", "11:00")
        # Then
        self.assertEqual(shown(result), DONE, f"수요일 11:00 2개: 기대 「{DONE}」, 화면 「{result['message']}」")
        self.assertTrue(result["message"].startswith("예약 완료: 확인 번호 P"), f"확인 번호 문구: 화면 「{result['message']}」")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1}, "접수 뒤 저장된 수: 기대 예약 1건 · 알림 1건")

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-002
    def test_ok_rejected_reservation_saves_nothing(self):
        # Given
        product = make_walnut(self.category, self.store)
        # When: 12-02(수) 19:45, 2개(영업시간 밖)
        with frozen_now(NOW):
            result = reserve(self.client, self.store, product.slug, 2, "2026-12-02", "19:45")
        # Then
        self.assertEqual(shown(result), MSG_HOURS, f"19:45 거절 안내: 기대 「{MSG_HOURS}」, 화면 「{result['message']}」")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0}, "거절 뒤 저장된 수: 기대 예약 0건 · 알림 0건")

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_business_hours_until_30_minutes_before_closing(self):
        for pickup_time, expected in (("19:30", DONE), ("19:31", MSG_HOURS), ("08:00", DONE), ("07:59", MSG_HOURS)):  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(pickup_time=pickup_time):
                # Given
                product = make_walnut(self.category, self.store)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, 1, "2026-12-02", pickup_time)
                # Then
                self.assertEqual(shown(result), expected, f"12-02(수) {pickup_time} 1개: 기대 「{expected}」, 화면 「{result['message']}」")

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_starts_two_hours_from_now(self):
        for pickup_time, expected in (("16:00", DONE), ("15:59", MSG_LEAD)):  # 지금 = 14:00, 같은 날(12-01 화)
            with self.subTest(pickup_time=pickup_time):
                # Given
                product = make_walnut(self.category, self.store)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, 1, "2026-12-01", pickup_time)
                # Then
                self.assertEqual(shown(result), expected, f"지금 14:00, 12-01 {pickup_time} 1개: 기대 「{expected}」, 화면 「{result['message']}」")

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        for pickup_date, expected in (("2026-12-08", DONE), ("2026-12-09", MSG_DAYS)):  # 12-08(화) = 7일째, 12-09(수) = 8일째
            with self.subTest(pickup_date=pickup_date):
                # Given
                product = make_walnut(self.category, self.store)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, 2, pickup_date, "11:00")
                # Then
                self.assertEqual(shown(result), expected, f"{pickup_date} 11:00 2개(오늘 12-01): 기대 「{expected}」, 화면 「{result['message']}」")

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        for quantity, expected in ((1, DONE), (10, DONE), (0, MSG_QUANTITY), (11, MSG_QUANTITY)):
            with self.subTest(quantity=quantity):
                # Given
                product = make_walnut(self.category, self.store, limit=20)
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, quantity, "2026-12-02", "11:00")
                # Then
                self.assertEqual(shown(result), expected, f"12-02(수) 11:00 {quantity}개: 기대 「{expected}」, 화면 「{result['message']}」")

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_over_daily_limit_rejected_with_remaining_quantity(self):
        # (먼저 있던 예약 날짜, 이번 수량, 정답): 먼저 12:00에 10개, 한도 12개. 이번 예약은 12-02(수) 12:00
        for prior_date, quantity, expected in (("2026-12-02", 3, MSG_OVER_2), ("2026-12-02", 2, DONE), ("2026-12-03", 10, DONE)):
            with self.subTest(prior_date=prior_date, quantity=quantity):
                # Given
                product = make_walnut(self.category, self.store, limit=12)
                with frozen_now(NOW):
                    prior = reserve(self.client, self.store, product.slug, 10, prior_date, "12:00")
                self.assertEqual(shown(prior), DONE, f"먼저 있던 예약({prior_date} 12:00 10개): 화면 「{prior['message']}」")
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, quantity, "2026-12-02", "12:00")
                # Then
                self.assertEqual(shown(result), expected, f"12-02 12:00에 {quantity}개(먼저 {prior_date} 12:00 10개, 한도 12개): 기대 「{expected}」, 화면 「{result['message']}」")

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_highest_priority_message_shown(self):
        # (이번 수량, 이번 날짜, 이번 시각, 먼저 있던 예약 (날짜, 시각, 수량) 또는 None, 정답) — 우선순위: 수량 → 날짜 범위 → 휴무 → 영업시간 → 2시간 → 한도
        rows = (
            (11, "2026-12-09", "19:45", None, MSG_QUANTITY),  # 수량 + 날짜 범위 + 영업시간
            (2, "2026-12-09", "19:45", None, MSG_DAYS),  # 날짜 범위 + 영업시간
            (11, "2026-12-07", "11:00", None, MSG_QUANTITY),  # 수량 + 월요일(휴무): 수량이 휴무보다 앞선다
            (2, "2026-12-14", "11:00", None, MSG_DAYS),  # 날짜 범위(13일 뒤) + 월요일(휴무): 날짜 범위가 휴무보다 앞선다
            (2, "2026-12-01", "07:00", None, MSG_HOURS),  # 영업시간 + 2시간(오늘 07:00은 14:00보다 이르다)
            (3, "2026-12-01", "15:30", ("2026-12-01", "17:00", 10), MSG_LEAD),  # 2시간 + 한도(10 + 3 > 12)
        )
        for quantity, pickup_date, pickup_time, prior_booking, expected in rows:
            with self.subTest(quantity=quantity, pickup_date=pickup_date, pickup_time=pickup_time):
                # Given
                product = make_walnut(self.category, self.store, limit=12)
                if prior_booking:
                    with frozen_now(NOW):
                        prior = reserve(self.client, self.store, product.slug, prior_booking[2], prior_booking[0], prior_booking[1])
                    self.assertEqual(shown(prior), DONE, f"먼저 있던 예약 {prior_booking}: 화면 「{prior['message']}」")
                # When
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, product.slug, quantity, pickup_date, pickup_time)
                # Then
                self.assertEqual(shown(result), expected, f"{pickup_date} {pickup_time} {quantity}개: 기대 「{expected}」, 화면 「{result['message']}」")

    # 기능: 「예약 현황」 표는 예약한 날짜 · 매장 · 상품별 합계와 하루 한도를 보여 준다 (ST) · F-PICKUP-010 · T-PICKUP-010-INT-001
    def test_st_status_table_shows_reserved_totals_and_limit(self):
        # Given: 12-02 11:00에 10개 + 12:00에 2개, 12-03 11:00에 1개(호두 깜빠뉴, 본점 한도 12개)
        product = make_walnut(self.category, self.store, limit=12)
        with frozen_now(NOW):
            for quantity, pickup_date, pickup_time in ((10, "2026-12-02", "11:00"), (2, "2026-12-02", "12:00"), (1, "2026-12-03", "11:00")):
                made = reserve(self.client, self.store, product.slug, quantity, pickup_date, pickup_time)
                self.assertEqual(shown(made), DONE, f"{pickup_date} {pickup_time} {quantity}개 예약: 화면 「{made['message']}」")
        # When
        rows = status_rows(self.client)
        # Then
        store_label = "본점 (08:00~20:00, 월요일 휴무)"
        expected_rows = (
            {"date": "12-02(수)", "store": store_label, "product": "호두 깜빠뉴", "total": "12개", "limit": "12개", "state": "정상"},
            {"date": "12-03(목)", "store": store_label, "product": "호두 깜빠뉴", "total": "1개", "limit": "12개", "state": "정상"},
        )
        self.assertEqual(len(rows), len(expected_rows), f"예약 현황 표 줄 수: 기대 {len(expected_rows)}줄, 화면 {len(rows)}줄")
        for index, expected in enumerate(expected_rows):  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(date=expected["date"]):
                self.assertEqual(rows[index], expected, f"예약 현황 표 {index + 1}번째 줄: 기대 {expected}, 화면 {rows[index]}")
