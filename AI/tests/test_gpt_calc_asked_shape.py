"""Figures shown as asked: the largest change rather than a total, ties together, a series' two ends."""
import asyncio
from datetime import date
from io import BytesIO

from openpyxl import Workbook

from app.agent.query.composite_split import split_compound_question
from app.agent.query.gpt_calc_answers import fallback_answer
from app.agent.query.gpt_calc_stacked import statement_and_period_tables
from app.agent.query.question_index import build_question_data_index
from app.agent.query.tabular_catalog import build_query_tables
from app.services.workbook_parser import parse_workbook
from app.agent.query.gpt_calc_models import CalcPlan
from tests.test_gpt_calc_fallback import NOTHING, _Planner, _table


class _Stack(_Planner):
    async def plan(self, question, tables, note="", groups=None):  # the plan names the table by its place
        self.notes.append(note)
        return CalcPlan.model_validate(self.plans[0])


def _book(sheets):
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    stream = BytesIO()
    book.save(stream)
    summary = parse_workbook("book.xlsx", stream.getvalue())
    return summary, build_question_data_index("book.xlsx", stream.getvalue(), summary)


def _months(dated=True):
    return _book({f"{month}월": [["일자", "품목", "출고량"] if dated else ["품목", "출고량"],
                                 *([date(2024, month, 5), "볼트", total // 2] if dated else ["볼트", total // 2],
                                   [date(2024, month, 9), "너트", total // 2] if dated else ["너트", total // 2])]
                  for month, total in [(6, 1000), (7, 1440), (8, 1880)]})


def _asked(question, plan, book=None):
    summary, index = book or _months()
    return asyncio.run(fallback_answer(question, summary, index, NOTHING, _Planner(plan))).answer


def test_the_largest_change_is_picked_among_the_changes_and_ties_are_both_shown() -> None:
    total = lambda month: f"[{month}월!C2]+[{month}월!C3]"  # noqa: E731
    items = [{"label": f"{month}월 합계", "expression": total(month)} for month in (6, 7, 8)] + [
        {"label": "7월 증가", "expression": f"({total(7)})-({total(6)})"},
        {"label": "8월 증가", "expression": f"({total(8)})-({total(7)})"}]
    plan = {"kind": "cells", "method": "증가량", "table": None, "cells": {"items": items, "keep": "max"}}
    answer = _asked("전월 대비 출고량이 가장 많이 늘어난 달은?", plan)
    assert "7월 증가" in answer and "8월 증가" in answer and "공동 최대 2개" in answer and "8월 합계" not in answer, answer
    assert "8월 합계" in _asked("출고량 합계가 가장 큰 달은?", plan), "a total asked is still picked among all"


def test_one_change_is_picked_of_two_and_a_series_is_compared_at_its_ends() -> None:
    sales = _book({"Sales": [["Date", "금액"], [date(2024, 1, 5), 20], [date(2024, 2, 5), 35], [date(2024, 3, 5), 35]]})
    plan = lambda **changes: {"kind": "table", "method": "월별", "cells": None, "table": _table(  # noqa: E731
        group_by=["Date"], period="month", measure="금액", **changes)}
    answer = _asked("전월 대비 금액 증가량이 가장 큰 달은?", plan(versus_previous="difference", order="desc", pick="nth", n=1), sales)
    assert "2024-02: 15" in answer and "2024-03" not in answer, answer
    answer = _asked("금액 변화를 시작 값과 마지막 값 기준으로 비교해줘", plan(), sales)
    assert "처음과 마지막" in answer and "2024-01 → 2024-03: +15 (+75.00%)" in answer and "2024-02" not in answer, answer
    assert "2024-02" in _asked("월별 금액은?", plan(), sales)
    spread = {"kind": "table", "method": "차이", "cells": None, "table": _table(measure="금액", aggregate="range")}
    answer = _asked("금액 변화를 시작 값과 마지막 값 기준으로 비교해줘", spread, sales)
    assert "차이" not in answer, answer  # max - min twice is not the change from the first value to the last


def test_a_pick_or_a_tie_after_a_question_is_one_request_and_month_sheets_are_stacked() -> None:
    assert split_compound_question("팀별로 연장근무 합계를 비교하고 가장 많은 팀을 알려줘") is None
    assert split_compound_question("합계가 가장 많은 팀은 어디야? 공동 1위가 있으면 전부 알려줘.") is None
    assert split_compound_question("인원 변화를 비교하고, 부서별 건수를 알려줘").parts[1] == "부서별 건수를 알려줘"
    assert split_compound_question("매출은? 공동 구매 건수는?").parts == ("매출은?", "공동 구매 건수는?")
    for dated in (True, False):  # 일자 or not, 6월 · 7월 · 8월 of the same columns are one table too
        summary, index = _months(dated)
        tables = statement_and_period_tables(build_query_tables(summary), index)
        assert [table.source_kind.startswith("stacked") for table in tables] == ([True] + [False] * 3 if dated
                                                                                 else [False] * 3 + [True])
    plan = {"kind": "table", "method": "월별", "cells": None, "table": _table(table=3, measure="출고량", group_by=["시트"])}
    answer = asyncio.run(fallback_answer("월별 출고량 합계는?", summary, index, NOTHING, _Stack(plan))).answer
    assert "6월: 1,000" in answer and "8월: 1,880" in answer, answer


def test_two_sheets_compared_are_not_added_together() -> None:
    summary, index = _months(False)
    both = {"kind": "table", "method": "품목별", "cells": None, "table": _table(
        table=3, measure="출고량", group_by=["품목"], filters=[{"column": "시트", "op": "in", "value": "6월,7월"}])}
    planner = _Stack(both)
    answer = asyncio.run(fallback_answer("6월보다 7월에 출고량이 늘어난 품목은?", summary, index, NOTHING, planner)).answer
    assert "볼트: 1,220" not in answer and planner.notes[1], answer  # 500 + 720 is neither month's
    monthly = {"kind": "table", "method": "월별", "cells": None, "table": _table(table=3, measure="출고량", group_by=["시트"])}
    answer = asyncio.run(fallback_answer("전월 대비 출고량 증가량은?", summary, index, NOTHING, _Stack(monthly))).answer
    assert "7월: 440" in answer and "8월: 440" in answer, answer
