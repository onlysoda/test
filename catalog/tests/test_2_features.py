"""문제 2 회귀 테스트 — 골드 회원 금액(업무 규칙 P1~P4)과 그 수정이 건드리는 화면(주문 저장 · 헤더 배너).

고치기 전에도 고친 뒤에도 통과해야 한다. 맞다고 볼 값은 docs/rules-2.md 로 계산한 값이다(지금 화면 값을 베끼지 않았다).
데이터는 notes/keep-2.md 의 「정답 데이터셋」 한 줄 = subTest 한 행이다.
장바구니의 정가 4,350원 골드 단가(3,910원이어야 하는데 지금 3,920원)는 알려진 버그라 재현 테스트 C1이 맡는다.
그래서 이 파일의 4,350원 골드 행은 장바구니 단가를 보지 않고, 장바구니 금액은 끝자리 버림이 없는 5,000원으로 확인한다.
"""

import re

from django.test import TestCase, override_settings

from catalog.models import Order, OrderLine
from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import screen_prices, set_tier

BANNER = re.compile(r'id="member-banner"[^>]*>(.*?)</', re.S)
ORDER_TOTAL = re.compile(r'id="order-total"[^>]*>(.*?)</', re.S)
GOLD_10 = {"basic": 0, "gold": 10}


def text_of(pattern, html):
    """화면 글자 한 칸(없으면 빈 글자)."""
    found = pattern.search(html)
    return " ".join(re.sub(r"<[^>]+>", "", found.group(1)).split()) if found else ""


def order_amount(client, items, tier="gold"):
    """도구(pricing_flow)는 상품 하나만 주문하므로, 상품 여럿을 한 주문에 담는 일만 여기서 한다 → 주문 완료 화면의 주문 금액."""
    set_tier(client, tier)
    client.post("/cart/clear/")
    for product, quantity in items:
        client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
    html = client.post("/order/", follow=True).content.decode("utf-8")
    return text_of(ORDER_TOTAL, html)


class MemberPriceFeatureTest(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_everywhere(self):
        rows = (  # (등급, 정가, 수량, {화면: 정답})  — 정답 데이터셋 한 줄 = 한 행
            ("basic", 4350, 1, {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원"}),
            ("gold", 4350, 1, {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),  # 골드 장바구니 단가는 C1
            ("basic", 2995, 3, {"cart_unit": "2,995원", "cart_line": "8,985원", "cart_total": "8,985원",
                                "order_unit": "2,995원", "order_total": "8,985원", "banner": ""}),
        )
        for tier, price, quantity, expected in rows:
            with self.subTest(tier=tier, price=price, quantity=quantity):
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)  # When
                for screen, shown in expected.items():  # Then
                    self.assertEqual(seen[screen], shown,
                                     f"{tier} 등급 정가 {price:,}원 × {quantity}개: {screen} 기대 「{shown}」, 화면 「{seen[screen]}」")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_drops_under_ten(self):
        rows = (  # 4,350 × 90 ÷ 100 = 3,915 → 3,910 / 5,000 × 90 ÷ 100 = 4,500
            (4350, "3,910원", ("list", "detail", "order_unit")),  # 장바구니 단가는 C1
            (5000, "4,500원", ("list", "detail", "cart_unit", "order_unit")),
        )
        for price, shown, screens in rows:
            with self.subTest(price=price):
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")  # When
                for screen in screens:  # Then
                    self.assertEqual(seen[screen], shown,
                                     f"골드 정가 {price:,}원: {screen} 기대 「{shown}」, 화면 「{seen[screen]}」")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_order_amount_is_line_amounts_summed(self):
        rows = (  # (담는 상품 [(정가, 수량)], 주문 금액)
            ([(4350, 2)], "7,820원"),  # 줄 금액 3,910 × 2 = 7,820
            ([(4350, 2), (5000, 1)], "12,320원"),  # 7,820 + 4,500 = 12,320
        )
        for items, shown in rows:
            with self.subTest(items=items):
                cart = [(make_product("호두 깜빠뉴", make_category(), price=price), quantity) for price, quantity in items]  # Given
                amount = order_amount(self.client, cart)  # When
                self.assertEqual(amount, shown, f"골드 주문 {items}: 주문 금액 기대 「{shown}」, 화면 「{amount}」")  # Then

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_cart_line_and_total_follow_quantity(self):
        # Given — 장바구니 금액은 끝자리 버림이 없는 5,000원(골드 4,500원)으로 본다. 4,350원 골드는 C1이 맡는다.
        product = make_product("호두 깜빠뉴", make_category(), price=5000)
        # When
        seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")
        # Then — 4,500원 × 2 = 9,000원
        for screen in ("cart_line", "cart_total", "order_total"):
            self.assertEqual(seen[screen], "9,000원", f"골드 4,500원 × 2개: {screen} 기대 「9,000원」, 화면 「{seen[screen]}」")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    @override_settings(MEMBER_DISCOUNT_RATES=GOLD_10)
    def test_p4_banner_shows_applied_rate(self):
        for rate, shown in ((10, "골드 회원 10% 할인"),):  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(rate=rate):
                product = make_product("호두 깜빠뉴", make_category(), price=4350)  # Given
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")  # When
                self.assertEqual(seen["banner"], shown, f"할인율 {rate}% 골드: 배너 기대 「{shown}」, 화면 「{seen['banner']}」")  # Then

    # 기능: 주문하면 주문 1건이 저장되고 장바구니가 비워진다 (P5) · F-PRICING-008 · T-PRICING-008-INT-001
    def test_p5_order_saves_one_order_and_empties_cart(self):
        rows = (  # (등급, 정가, 수량, 저장된 주문 금액)
            ("gold", 4350, 2, 7820),
            ("basic", 2995, 3, 8985),
        )
        for tier, price, quantity, saved_total in rows:
            with self.subTest(tier=tier, price=price, quantity=quantity):
                Order.objects.all().delete()
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                screen_prices(self.client, product.slug, quantity=quantity, tier=tier)  # When — 담고 주문까지
                cart_rows = read_rows(self.client.get("/cart/").content.decode("utf-8").replace("<tr data-line=", "<tr data-product="))
                # Then
                self.assertEqual(Order.objects.count(), 1, f"{tier} 주문 1번 → 기대 주문 1건, 저장된 주문 {Order.objects.count()}건")
                self.assertEqual(OrderLine.objects.count(), 1, f"기대 주문 줄 1건, 저장된 줄 {OrderLine.objects.count()}건")
                self.assertEqual(Order.objects.get().total, saved_total,
                                 f"{tier} 정가 {price:,}원 × {quantity}개: 저장된 주문 금액 기대 {saved_total:,}원, 저장 {Order.objects.get().total:,}원")
                self.assertEqual(cart_rows, [], f"주문 뒤 장바구니에 {len(cart_rows)}줄이 남아 있다(기대 0줄)")

    # 기능: 헤더 배너가 모든 화면에 나온다 (P6) · F-PRICING-009 · T-PRICING-009-FUNC-001
    @override_settings(MEMBER_DISCOUNT_RATES=GOLD_10)
    def test_p6_banner_on_every_screen(self):
        # Given — 골드 등급, 주문 한 건(주문 완료 화면 주소가 필요하다)
        product = make_product("호두 깜빠뉴", make_category(), price=4350)
        screen_prices(self.client, product.slug, quantity=1, tier="gold")
        order_url = f"/order/{Order.objects.get().id}/"
        screens = (  # 정답 데이터셋 한 줄 = 한 행
            ("홈", "/"),
            ("상품 목록", "/products/"),
            ("상품 상세", f"/products/{product.slug}/"),
            ("장바구니", "/cart/"),
            ("주문 완료", order_url),
            ("예약 화면", "/reservations/new/"),
        )
        for label, url in screens:
            with self.subTest(screen=label):
                response = self.client.get(url)  # When
                self.assertEqual(response.status_code, 200, f"{label} {url} 응답 {response.status_code}(기대 200)")  # Then
                banner = text_of(BANNER, response.content.decode("utf-8"))
                self.assertEqual(banner, "골드 회원 10% 할인", f"{label}: 배너 기대 「골드 회원 10% 할인」, 화면 「{banner}」")
