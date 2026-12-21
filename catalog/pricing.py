"""회원가 계산 — 목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 모두 이 모듈의 값을 쓴다.

할인율은 운영 설정(bakery/settings.py의 회원 할인율 표) 한 곳에서만 읽는다.
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%)."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가와 회원 등급으로 화면에 보일 단가(원)를 계산한다.

    일반 등급은 정가 그대로다. 그 밖의 등급은 정가 × (100 − 할인율) ÷ 100에서 10원 미만을 버린다.
    """
    if tier == "basic":
        return price
    discounted = price * (100 - discount_rate(tier)) // 100
    return discounted - discounted % 10
