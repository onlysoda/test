"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다.

고치기 전에는 실패하는 것이 정상이고, 고친 뒤에는 통과해야 한다.
맞다고 볼 값은 docs/rules-2.md 로 계산한 값이다: 호두 깜빠뉴 4,350원, 골드 10% → 3,910원, 2개 → 7,820원.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


def walnut():
    return make_product("호두 깜빠뉴", make_category(), price=4350, slug="walnut-campagne")


class MemberPriceProblemTest(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail_price(self):
        # Given
        walnut()
        # When
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then — 규칙: 4,350 × 90 ÷ 100 = 3,915 → 3,910원, 2개 7,820원
        self.assertEqual(seen["detail"], "3,910원", f"상세 회원가 기대 「3,910원」, 화면 「{seen['detail']}」")
        self.assertEqual(seen["cart_unit"], seen["detail"], f"장바구니 단가 「{seen['cart_unit']}」 ≠ 상세 회원가 「{seen['detail']}」")
        self.assertEqual(seen["cart_total"], seen["order_total"], f"장바구니 합계 「{seen['cart_total']}」 ≠ 주문 금액 「{seen['order_total']}」")
        self.assertEqual(seen["order_total"], "7,820원", f"주문 금액 기대 「7,820원」, 화면 「{seen['order_total']}」")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_five_screens_follow_rate_setting(self):
        # Given — 할인율을 테스트 안에서만 15%로 덮어쓴다(규칙: 4,350 × 85 ÷ 100 = 3,697 → 3,690원)
        walnut()
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then
        report = follow_report(seen)
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, len(report), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_read_from_one_setting_without_literals(self):
        # Given · When — 앱 코드를 읽어 설정 참조와 하드코딩 위치를 모은다
        found = source_report()
        # Then
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조 기대 1곳, 지금 {len(found['setting_reads'])}곳: {found['setting_reads']}")
        self.assertEqual(found["literals"], [], f"할인 숫자 · 문구 하드코딩 기대 0곳, 지금 {len(found['literals'])}곳: {found['literals']}")
