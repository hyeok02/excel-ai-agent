"""Tied values are told as ties, a sentence saying how to answer stays with its question, a range cites its cells."""
import asyncio
import os
from io import BytesIO

from openpyxl import Workbook

from app.agent.query.composite_split import split_compound_question
from app.agent.query.gpt_calc_answers import fallback_answer
from app.agent.query.question_index import build_question_data_index
from app.services.workbook_parser import parse_workbook
from tests.test_gpt_calc_fallback import NOTHING, _Planner, _table
from tests.test_ranked_group_answers import _answer

TIED = [["Category", "Product", "Amount"], ["Cookies", "Chip", 20], ["Bars", "Carrot", 20], ["Crackers", "Oat", 20],
        ["Snacks", "Wheat", 5]]


def _book(rows, title="기말재고", blank=4):
    book = Workbook()
    sheet = book.active
    sheet.title = title
    for _ in range(blank):
        sheet.append([])
    for row in rows:
        sheet.append(row)
    stream = BytesIO()
    book.save(stream)
    summary = parse_workbook("book.xlsx", stream.getvalue())
    return summary, build_question_data_index("book.xlsx", stream.getvalue(), summary), stream.getvalue()


def test_tied_groups_share_their_place_in_a_ranking() -> None:
    answer = _answer("품목별 금액 합계는?", rows=TIED).answer
    assert "1. Bars 20, 1. Cookies 20, 1. Crackers 20, 4. Snacks 5" in answer or "1. Cookies 20, 1. Bars 20" in answer, answer
    summary, index, _ = _book(TIED, "Sales", 0)
    plan = {"kind": "table", "method": "합계 순위", "cells": None, "table": _table(group_by=["Category"], order="desc")}
    answer = asyncio.run(fallback_answer("q", summary, index, NOTHING, _Planner(plan))).answer
    assert answer.count("1. ") == 3 and "4. Snacks: 5" in answer, answer


def test_a_sentence_only_saying_what_to_show_is_part_of_the_question() -> None:
    assert split_compound_question("그래놀라 다음으로 판매금액이 큰 품목은 뭐야? 품목과 금액을 알려줘.") is None
    assert split_compound_question("매출 1위 지역은? 지역과 매출을 알려줘") is None
    assert split_compound_question("매출 합계는? 고객 수를 알려줘.").parts == ("매출 합계는?", "고객 수를 알려줘.")
    assert split_compound_question("매출 합계는? 매출 평균을 알려줘").parts[1] == "매출 평균을 알려줘"


def test_a_named_range_cites_the_cells_it_adds() -> None:
    rows = [["코드", "품목", "창고", "기말재고"], *[[f"P{n}", name, "A", qty] for n, (name, qty) in
                                              enumerate([("볼트", 30), ("너트", 40), ("와셔", 20), ("스프링", 50), ("핀", 40)])]]
    summary, index, _ = _book(rows)
    plan = {"kind": "table", "method": "합계", "cells": None, "table": _table(measure="기말재고")}
    answer = asyncio.run(fallback_answer("기말재고!D6:D10의 합계는?", summary, index, NOTHING, _Planner(plan)))
    assert "180" in answer.answer and {"D6", "D10"} <= {item.reference for item in answer.evidence}, answer
    plan["table"]["filters"] = [{"column": "품목", "op": "eq", "value": name} for name in ("볼트", "와셔")]
    answer = asyncio.run(fallback_answer("기말재고!B6:D10에서 볼트와 와셔만 합계는?", summary, index, NOTHING, _Planner(plan)))
    cited = {item.reference for item in answer.evidence}
    assert "50" in answer.answer and {"D6", "D8"} <= cited and not {"D7", "D9", "D10"} & cited, cited  # the rows summed


def _report(book, tmp_path):
    from app.services.insights.models import AnalysisDepth, WorkbookInsightReport
    from app.services.insights.narratives.large_tables import reading
    from app.services.insights.verification.prepared_validation import prepare_validation
    from app.services.insights.verification.validator import validate_workbook_insights
    from app.services.workbook_details.sample_caps import wider_samples
    path = os.path.join(tmp_path, "out.xlsx")
    book.save(path)
    content = open(path, "rb").read()
    with wider_samples(True):
        summary = parse_workbook("out.xlsx", content)
    with reading(content):
        prepared = prepare_validation(summary, AnalysisDepth.AUTO)
    return validate_workbook_insights(WorkbookInsightReport(overview="", insights=[], limitations=[]),
                                      prepared.context, prepared)


def test_items_moving_by_the_same_amount_have_no_largest_change(tmp_path) -> None:
    book = Workbook()
    book.remove(book.active)
    for step, month in enumerate((6, 7, 8)):
        sheet = book.create_sheet(f"{month}월")
        sheet.append(["품목", "출고량"])
        for place, item in enumerate(["볼트", "너트", "와셔", "스프링", "핀", "리벳", "라벨지", "테이프"], 1):
            sheet.append([item, 100 * place + 55 * step])
    facts = " ".join(item.fact for item in _report(book, tmp_path).insights)
    assert "8개 모두 110씩 증가해 변화 폭이 같습니다" in facts and "가장 큽니다" not in facts, facts


def test_insights_name_every_tied_item_and_every_period_sheet(tmp_path) -> None:
    from datetime import date
    book = Workbook()
    book.remove(book.active)
    for month in (6, 7, 8):
        sheet = book.create_sheet(f"{month}월")
        sheet.append(["일자", "품목", "출고량"])
        for day, (item, qty) in enumerate([("볼트", 500), ("너트", 500), ("와셔", 300), ("스프링", 100)], 1):
            sheet.append([date(2024, month, day * 5), item, qty + month])
    report = _report(book, tmp_path)
    assert "‘6월’·‘7월’·‘8월’ 시트에 2024년 6월~8월 기록 12건" in report.overview, report.overview
    assert "볼트·너트(506)" in report.overview and "함께 가장 많고" in report.overview, report.overview
