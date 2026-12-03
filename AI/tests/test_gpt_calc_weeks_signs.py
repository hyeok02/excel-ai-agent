"""주별 over dates is weeks, not days of the week; a sign written in GPT's answer is checked with its size."""
import asyncio
from datetime import date

from app.agent.query.gpt_calc_answers import fallback_answer
from app.agent.query.gpt_calc_draft_check import numbers_hold
from tests.test_gpt_calc_fallback import NOTHING, _Planner, _table
from tests.test_tied_answers import _book


def test_a_weekly_count_over_dates_is_grouped_by_week() -> None:
    days = [date(2024, 1, 1), date(2024, 1, 3), date(2024, 1, 8), date(2024, 1, 9), date(2024, 1, 10)]
    summary, index, _ = _book([["Date", "Policy"], *[[day, f"P{n}"] for n, day in enumerate(days)]], "Sales", 0)
    plan = {"kind": "table", "method": "주별 건수", "cells": None,
            "table": _table(group_by=["Date"], period="weekday", measure=None, aggregate="count")}
    weekly = asyncio.run(fallback_answer("주별 계약 건수 알려줘", summary, index, NOTHING, _Planner(plan))).answer
    assert "2024-W01: 2" in weekly and "2024-W02: 3" in weekly and "월요일" not in weekly, weekly
    daily = asyncio.run(fallback_answer("요일별 계약 건수 알려줘", summary, index, NOTHING, _Planner(plan))).answer
    assert "월요일: 2" in daily, daily
    plan["table"]["period"] = "none"  # the dates grouped as they are: each day, unless weeks are asked
    weekly = asyncio.run(fallback_answer("주별 계약 건수 알려줘", summary, index, NOTHING, _Planner(plan))).answer
    assert "2024-W02: 3" in weekly and "2024-01-08" not in weekly, weekly
    daily = asyncio.run(fallback_answer("일자별 계약 건수 알려줘", summary, index, NOTHING, _Planner(plan))).answer
    assert "2024-W02" not in daily, daily


def test_a_minus_written_in_an_answer_must_hold_with_its_sign() -> None:
    for written in ("-120원 감소했습니다", "잔액은-120원입니다.", "잔액은 마이너스 120원입니다.", "잔액은 △120원",
                    "당월 영업손익−120원(적자)입니다.", "1월 -120원 적자", "1분기-120원", "매출 100원 -120원 손실"):
        assert not numbers_hold(written, [120.0]), written  # a cell holding 120 is no -120, however the minus is written
    assert numbers_hold("120원 감소했습니다", [120.0])  # the word tells the direction
    for written in ("가격 범위는 100-999원입니다.", "가격 범위는 100~999원입니다.", "P-999 코드"):
        assert not numbers_hold(written, [100.0]), written  # a number after a hyphen is still read: 999 is no cell
    assert numbers_hold("2025년 826대-2024년 650대 = 176대", [826.0, 650.0])  # a hyphen between two years subtracts
    for written in ("비율은 5%-8%입니다", "비율은 5~8%입니다", "비율은 5에서 8%로", "증가율은 7%입니다"):
        assert not numbers_hold(written, [100.0, 8.0]), written  # a small percent is a figure, not a list number
    assert numbers_hold("증가율은 5%입니다", [100.0, 105.0]) and numbers_hold("1. 매출 120원", [120.0])
    for written in ("가격 범위는 100원-999원입니다.", "가격 범위는 100원~999원입니다.", "비율은 5%-8%입니다"):
        assert numbers_hold(written, [100.0, 999.0, 5.0, 8.0]), written  # a hyphen after an amount and its unit: a range
    assert numbers_hold("1,200원에서 1,080원으로 -120원", [1200.0, 1080.0])  # 1,080 - 1,200
