"""회원 등급별 할인율과 회원가 계산 — 모든 화면(목록 · 상세 · 장바구니 · 주문 · 배너)이 여기서 읽는다.

할인율은 운영 설정 MEMBER_DISCOUNT_RATES 한 곳에서만 읽고, 끝자리 처리(10원 미만 버림)도 이 파일 한 곳에만 둔다.
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 일반 등급은 0이다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_unit_price(price, tier):
    """정가와 회원 등급으로 화면에 보일 단가(원). 할인이 없으면 정가 그대로, 있으면 10원 미만을 버린다."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
