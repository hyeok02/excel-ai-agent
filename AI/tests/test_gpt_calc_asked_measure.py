"""A plan is calculated as the question asks it: the sum when a sum is asked, the change when 전월 대비 is asked."""
from tests.test_gpt_calc_fallback import _table
from tests.test_gpt_calc_scope import _asked


def _plan(method, **table):
    return {"kind": "table", "method": method, "cells": None, "table": _table(**table)}


def test_a_sum_ranking_read_as_a_mean_is_ranked_by_the_sum() -> None:
    answer, _ = _asked("City별 Amount 합계 순위는?", _plan("City별 평균 순위", group_by=["City"], aggregate="mean", order="desc"))
    assert "170" in answer.answer and "85" not in answer.answer, answer.answer  # Boston 100 + 70, not their mean
    kept, _ = _asked("City별 Amount 평균 순위는?", _plan("City별 평균 순위", group_by=["City"], aggregate="mean", order="desc"))
    assert "85" in kept.answer, kept.answer


def test_a_change_from_the_previous_month_is_each_months_change_not_its_total() -> None:
    monthly = _plan("월별 합계", group_by=["Date"], period="month")
    answer, _ = _asked("전월 대비 Amount 증가량은?", monthly)
    assert "2023-03: 60" in answer.answer and "2023-03: 90" not in answer.answer, answer.answer
    one = _plan("3월 합계", filters=[{"column": "Date", "op": "month", "value": "2023-03"}])
    answer, planner = _asked("2023년 3월 Amount의 전월 대비 증가량은?", one, one)
    assert "90" not in answer.answer.split("(")[0] and planner.notes[1], answer.answer  # March's total is not its change
