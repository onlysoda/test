"""문제 1 회귀 테스트 — 상품 목록에 보이는 값(업무 규칙 R1~R7)과 상품 상세의 별점.

고치기 전에도 고친 뒤에도 통과해야 한다. 맞다고 볼 값은 docs/rules-1.md 로 계산한 값이다(지금 화면 값을 베끼지 않았다).
데이터는 notes/keep-1.md 의 「정답 데이터셋」대로 작게 만든다.
재고 · 별점 데이터에는 서로 다른 집계가 부풀리지 않는지 보려고 재고 여러 줄 · 리뷰 여러 개를 함께 넣는다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

LIST = "/products/"
DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def screen_rows(client, url=LIST):
    response = client.get(url)
    assert response.status_code == 200, f"{url} 응답 {response.status_code}"
    return read_rows(response.content)


def detail_rating(client, product):
    """상품 상세 화면에서 리뷰 제목 옆에 보이는 별점 글자."""
    html = client.get(f"/products/{product.slug}/").content.decode("utf-8")
    found = DETAIL_RATING.search(html)
    return " ".join(found.group(1).split()) if found else None


class ProductListFeatureTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)
        self.open_a = make_store("본점")
        self.open_b = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    # ---- R1 ----

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_listed(self):
        for name in ["가 케이크", "나 케이크", "다 케이크", "라 케이크", "마 케이크"]:
            make_product(name, self.cake)
        make_product("바 케이크(판매 중지)", self.cake, is_active=False)

        rows = screen_rows(self.client)
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → 기대 5줄, 화면 {len(rows)}줄")
        self.assertNotIn("바 케이크(판매 중지)", names(rows), "판매 중지 상품이 목록에 보인다")
        filtered = screen_rows(self.client, f"{LIST}?category=cake")
        self.assertEqual(len(filtered), 5, f"종류 선택 화면: 기대 5줄, 화면 {len(filtered)}줄")
        self.assertNotIn("바 케이크(판매 중지)", names(filtered), "종류 선택 화면에 판매 중지 상품이 보인다")

    # ---- R2 ----

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name_order(self):
        bread = make_category("식빵", "bread", display_order=2)  # 케이크보다 먼저 등록했어도 순서는 display_order
        # 등록 순서 · 이름순과 다르게 만든다: 식빵 「가래떡 식빵」은 이름이 가장 앞이지만 케이크 뒤에 나와야 한다
        make_product("우유 식빵", bread)
        make_product("호두 롤", self.cake)
        make_product("가래떡 식빵", bread)
        make_product("녹차 롤", self.cake)

        shown = names(screen_rows(self.client))
        expected = ["녹차 롤", "호두 롤", "가래떡 식빵", "우유 식빵"]
        self.assertEqual(shown, expected, f"종류 순서 → 이름 가나다순: 기대 {expected}, 화면 {shown}")
        in_category = names(screen_rows(self.client, f"{LIST}?category=cake"))
        self.assertEqual(in_category, ["녹차 롤", "호두 롤"], f"케이크만 선택: 기대 [녹차 롤, 호두 롤], 화면 {in_category}")

    # ---- R3 ----

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredient_limit_boundary(self):
        # 넣은 순서와 가나다순이 다르게 한다(3개 · 4개의 경계 양쪽)
        make_product("재료 셋", self.cake, ingredients=["호두", "버터", "밀가루"])
        make_product("재료 넷", self.cake, ingredients=["카카오", "우유", "설탕", "계란"])

        rows = by_name(screen_rows(self.client))
        self.assertEqual(rows["재료 셋"]["ingredients"], "밀가루, 버터, 호두",
                         f"재료 3개 → 기대 「밀가루, 버터, 호두」(외 N개 없음), 화면 「{rows['재료 셋']['ingredients']}」")
        self.assertEqual(rows["재료 넷"]["ingredients"], "계란, 설탕, 우유 외 1개",
                         f"재료 4개 → 기대 「계란, 설탕, 우유 외 1개」, 화면 「{rows['재료 넷']['ingredients']}」")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_and_more_count(self):
        # 업무 규칙 R3 예시: 재료 5개(호두, 버터, 밀가루, 설탕, 달걀) → 「달걀, 밀가루, 버터 외 2개」
        make_product("재료 다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        make_product("재료 없음", self.cake)

        rows = by_name(screen_rows(self.client))
        self.assertEqual(rows["재료 다섯"]["ingredients"], "달걀, 밀가루, 버터 외 2개",
                         f"재료 5개 → 기대 「달걀, 밀가루, 버터 외 2개」, 화면 「{rows['재료 다섯']['ingredients']}」")
        self.assertEqual(rows["재료 없음"]["ingredients"], "", f"재료 0개 → 기대 빈 칸, 화면 「{rows['재료 없음']['ingredients']}」")

    # ---- R4 ----

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sums_open_stores_only(self):
        # 영업 3 + 4, 휴업 10 → 7. 리뷰 · 재료도 여러 개 달아 집계가 서로 부풀리지 않는지 함께 본다
        make_product("재고 합계", self.cake, ingredients=["밀가루", "버터"],
                     stocks=[(self.open_a, 3), (self.open_b, 4), (self.closed, 10)], reviews=[4, 5, (1, True)])

        stock = by_name(screen_rows(self.client))["재고 합계"]["stock"]
        self.assertEqual(stock, "7개", f"영업 매장 3개 + 4개 + 휴업 매장 10개 → 기대 「7개」, 화면 「{stock}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_store_only_is_soldout(self):
        make_product("휴업에만 재고", self.cake, stocks=[(self.closed, 5)])
        make_product("영업 0 휴업 5", self.cake, stocks=[(self.open_a, 0), (self.closed, 5)])

        rows = by_name(screen_rows(self.client))
        for name in ["휴업에만 재고", "영업 0 휴업 5"]:
            self.assertEqual(rows[name]["stock"], "품절", f"{name}: 영업 매장 재고 0개(휴업 매장 5개) → 기대 「품절」, 화면 「{rows[name]['stock']}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_soldout_boundary(self):
        # 결과가 바뀌는 값(0개)과 한 칸 넘은 값(1개)
        make_product("재고 0개", self.cake, stocks=[(self.open_a, 0), (self.open_b, 0)])
        make_product("재고 1개", self.cake, stocks=[(self.open_a, 1), (self.open_b, 0)])
        make_product("재고 줄 없음", self.cake)

        rows = by_name(screen_rows(self.client))
        self.assertEqual(rows["재고 0개"]["stock"], "품절", f"영업 매장 재고 0개 → 기대 「품절」, 화면 「{rows['재고 0개']['stock']}」")
        self.assertEqual(rows["재고 1개"]["stock"], "1개", f"영업 매장 재고 1개 → 기대 「1개」, 화면 「{rows['재고 1개']['stock']}」")
        self.assertEqual(rows["재고 줄 없음"]["stock"], "품절", f"재고 기록 없음 → 기대 「품절」, 화면 「{rows['재고 줄 없음']['stock']}」")

    # ---- R5 ----

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_hidden_excluded_and_half_up_rounding(self):
        # 업무 규칙 R5 예시: 보이는 4 · 4 · 5 · 4 + 숨김 1 → 평균 4.25 → 「4.3 (4)」(Python round는 4.2)
        make_product("별점 평균", self.cake, stocks=[(self.open_a, 3), (self.open_b, 4)],
                     reviews=[4, 4, 5, 4, (1, True)])

        rating = by_name(screen_rows(self.client))["별점 평균"]["rating"]
        self.assertEqual(rating, "4.3 (4)", f"보이는 리뷰 4 · 4 · 5 · 4점 + 숨김 1점 → 기대 「4.3 (4)」, 화면 「{rating}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rounding_down_side(self):
        # 4.24는 4.2다(반올림이 아니라 올림으로 구현하면 4.3이 되는 값). 106점 / 25개 = 4.24
        make_product("별점 4.24", self.cake, stocks=[(self.open_a, 1), (self.open_b, 2)],
                     reviews=[5] * 6 + [4] * 19)

        rating = by_name(screen_rows(self.client))["별점 4.24"]["rating"]
        self.assertEqual(rating, "4.2 (25)", f"별점 합 106점 / 리뷰 25개 = 4.24 → 기대 「4.2 (25)」, 화면 「{rating}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_visible_reviews(self):
        make_product("리뷰 0개", self.cake, stocks=[(self.open_a, 2), (self.open_b, 2)])
        make_product("숨김만", self.cake, stocks=[(self.open_a, 2), (self.open_b, 2)], reviews=[(1, True), (2, True)])

        rows = by_name(screen_rows(self.client))
        self.assertEqual(rows["리뷰 0개"]["rating"], "리뷰 없음", f"리뷰 0개 → 기대 「리뷰 없음」, 화면 「{rows['리뷰 0개']['rating']}」")
        self.assertEqual(rows["숨김만"]["rating"], "리뷰 없음", f"숨김 리뷰만 2개 → 기대 「리뷰 없음」, 화면 「{rows['숨김만']['rating']}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review_shows_one_decimal(self):
        make_product("리뷰 1개", self.cake, stocks=[(self.open_a, 2), (self.open_b, 2)], reviews=[5])

        rating = by_name(screen_rows(self.client))["리뷰 1개"]["rating"]
        self.assertEqual(rating, "5.0 (1)", f"리뷰 1개(5점) → 기대 「5.0 (1)」, 화면 「{rating}」")

    # ---- R6 ----

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        first = make_product("링크 상품", self.cake, slug="cake-001")
        second = make_product("다른 상품", self.cake, slug="cake-002")

        rows = by_name(screen_rows(self.client))
        self.assertEqual(rows["링크 상품"]["href"], "/products/cake-001/", f"slug cake-001 → 기대 「/products/cake-001/」, 화면 「{rows['링크 상품']['href']}」")
        self.assertEqual(rows["다른 상품"]["href"], f"/products/{second.slug}/", f"slug {second.slug} → 기대 「/products/{second.slug}/」, 화면 「{rows['다른 상품']['href']}」")
        response = self.client.get(rows["링크 상품"]["href"])
        self.assertEqual(response.status_code, 200, f"상세 화면 응답 {response.status_code}")
        self.assertContains(response, first.name)

    # ---- R7 ----

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_visible_on_next_request(self):
        # 업무 규칙 R7 예시: 본점 재고 3 → 8로 바꾼 뒤 새로 고침 → 「12개」(8 + 4)
        product = make_product("재고 변경", self.cake, stocks=[(self.open_a, 3), (self.open_b, 4)])
        before = by_name(screen_rows(self.client))["재고 변경"]["stock"]
        self.assertEqual(before, "7개", f"본점 3개 + 강남점 4개 → 기대 「7개」, 화면 「{before}」")

        Stock.objects.filter(product=product, store=self.open_a).update(quantity=8)
        after = by_name(screen_rows(self.client))["재고 변경"]["stock"]
        self.assertEqual(after, "12개", f"본점 재고 3개 → 8개로 변경 후 새로 고침 → 기대 「12개」, 화면 「{after}」")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_visible_on_next_request(self):
        product = make_product("리뷰 변경", self.cake, stocks=[(self.open_a, 1)], reviews=[4, 4])
        self.assertEqual(by_name(screen_rows(self.client))["리뷰 변경"]["rating"], "4.0 (2)")

        added = Review.objects.create(product=product, rating=5)
        rating = by_name(screen_rows(self.client))["리뷰 변경"]["rating"]
        self.assertEqual(rating, "4.3 (3)", f"리뷰 4 · 4점에 5점 추가 후 새로 고침 → 기대 「4.3 (3)」, 화면 「{rating}」")

        Review.objects.filter(pk=added.pk).update(is_hidden=True)
        rating = by_name(screen_rows(self.client))["리뷰 변경"]["rating"]
        self.assertEqual(rating, "4.0 (2)", f"5점 리뷰를 숨긴 뒤 새로 고침 → 기대 「4.0 (2)」, 화면 「{rating}」")

    # ---- R8 (영향 범위에서 더한 새 기능) ----

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        cases = {
            "상세 평균": (dict(stocks=[(self.open_a, 3), (self.open_b, 4)], reviews=[4, 4, 5, 4, (1, True)]), "4.3 (4)"),
            "상세 4.24": (dict(stocks=[(self.open_a, 1), (self.open_b, 2)], reviews=[5] * 6 + [4] * 19), "4.2 (25)"),
            "상세 리뷰 없음": (dict(stocks=[(self.open_a, 1)]), "리뷰 없음"),
            "상세 리뷰 하나": (dict(stocks=[(self.open_a, 1)], reviews=[5]), "5.0 (1)"),
        }
        products = {name: make_product(name, self.cake, **data) for name, (data, _) in cases.items()}

        listed = by_name(screen_rows(self.client))
        for name, (_, expected) in cases.items():
            detail = detail_rating(self.client, products[name])
            self.assertEqual(detail, expected, f"{name}: 상세 화면 별점 기대 「{expected}」, 화면 「{detail}」")
            self.assertEqual(listed[name]["rating"], detail, f"{name}: 목록 「{listed[name]['rating']}」과 상세 「{detail}」이 다르다")
