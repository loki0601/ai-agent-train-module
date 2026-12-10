"""회원가 단일 계산 모듈 — 할인율 설정 참조와 10원 미만 버림 규칙을 한 곳에 둔다."""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%)을 설정에서 읽는다(유일한 설정 참조 지점)."""
    return settings.MEMBER_DISCOUNT_RATES.get(tier, 0)


def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다(10원 미만 버림, 규칙 P1·P2)."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10


def banner_text(tier):
    """헤더 배너에 표시할 실제 할인율 문구를 만든다(규칙 P4)."""
    rate = discount_rate(tier)
    if tier == "gold" and rate:
        return f"골드 회원 {rate}% 할인"
    return ""
