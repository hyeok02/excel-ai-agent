"""A plan held to the years and the range the question names, whichever way it calculates.

"2023년 Boston 합계" over a list of 2022 and 2023 rows is 70, not Boston's 170 of both years: a plan with no
condition on the dates is sent back, and not run when it comes back the same. "Sales!A1:D3 범위" holds for a
plan of cell formulas as for a table plan: cells outside the range are not there to be read.
"""
import re
from datetime import date, datetime

from openpyxl.utils import range_boundaries
from openpyxl.utils.cell import coordinate_from_string, column_index_from_string

from app.agent.query.gpt_calc_asked_shape import _ENDS as _ENDS_ASKED
from app.agent.query.gpt_calc_stacked import SHEET, sheets_problem

_YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


def year_problem(question, table, calc):
    """The years the question names that a plan over several years' rows leaves unfiltered, told back; else None."""
    named = {int(year) for year in _YEAR.findall(question)}
    if not named:
        return None
    for column in table.columns:
        years = {year for row in table.rows if (year := _year(row.values.get(column.id))) is not None}
        if len(years) < 2 or not named & years:
            continue
        names = {" ".join(str(column.header).split()).casefold(), column.id.casefold()}
        if any(str(year) in str(item.value) for item in calc.filters for year in named & years) or names & {
                " ".join(name.split()).casefold() for name in calc.group_by}:
            return None  # a filter holding the year asked ('2025' for 2026 is another year's total)
        return (f"The question names {sorted(named & years)}, but the plan does not keep that year's rows in "
                f"{column.header}: filter that column to the year (op year, or ge/lt on its dates).")
    return None


def still_missing(question, table, calc, headings):
    """A retried plan that still leaves out a named value, year or section is not run: its total is another's."""
    from app.agent.query.gpt_calc_checks import unused_values
    return bool(unused_values(question, table, calc) or year_problem(question, table, calc)
                or section_problem(question, calc, headings) or period_problem(question, calc, table))


def section_problem(question, calc, headings):
    """'2026년' naming one section of year headings that no filter of the plan keeps (under '2025년' is not it)."""
    from app.agent.query.ambiguity_labels import distinct_sheet_mentioned
    named = distinct_sheet_mentioned((headings or {}).values(), question)
    return bool(named) and not any(any(name in str(item.value) or str(item.value) in name for name in named)
                                   for item in calc.filters)  # 'under 2025년' for 2026년 is the wrong section


def in_scope(cells, scopes):
    """Only the cells inside a range the question names."""
    bounds = [(sheet, range_boundaries(area.replace("$", ""))) for sheet, area in scopes]
    return {reference: cell for reference, cell in cells.items() if any(
        sheet == getattr(cell, "sheet_name", None) and _inside(getattr(cell, "address", ""), box) for sheet, box in bounds)}


_AREA = re.compile(r"(?:'([^']+)'|([^\s\[\]()+\-*/,!']+))!\$?([A-Za-z]{1,3}\$?\d+)(?::\$?([A-Za-z]{1,3}\$?\d+))?")


def outside_scope(expression, scopes):
    """Cells or ranges of a formula plan that reach past the range the question names: SUM(Sales!D2:D7) for A1:D3."""
    bounds = [(sheet, range_boundaries(area.replace("$", ""))) for sheet, area in scopes]
    found = []
    bracketed = [(name, area) for name, area in re.findall(r"\[([^\[\]]+?)!([^\[\]!]+)\]", expression)]
    plain = [(match.group(1) or match.group(2), match.group(0).rpartition("!")[2])
             for match in _AREA.finditer(re.sub(r"\[[^\[\]]*\]", " ", expression))]  # [Cost variations!B4] keeps its space
    for name, area in bracketed + plain:
        sheet, corners = name.strip().strip("'"), [corner.replace("$", "").upper() for corner in area.split(":")]
        if not any(sheet == name and all(_inside(corner, box) for corner in corners) for name, box in bounds):
            found.append(f"{sheet}!{area}")
    return found


def _inside(address, box):
    try:
        letters, row = coordinate_from_string(address)
    except ValueError:
        return False
    left, top, right, bottom = box
    return left <= column_index_from_string(letters) <= right and top <= row <= bottom


def _year(value):
    if isinstance(value, (datetime, date)):
        return value.year
    if isinstance(value, str) and (found := re.match(r"\s*((?:19|20)\d{2})[-./]\d{1,2}", value)):
        return int(found[1])
    if isinstance(value, (int, float)) and not isinstance(value, bool) and float(value).is_integer() and 1900 <= value <= 2100:
        return int(value)
    return None


_SUM = re.compile(r"합계|총합|총액|합산|총\s*[가-힣A-Za-z]|\bsum\b|\btotal\b", re.I)
_MEAN = re.compile(r"평균|\baverage\b|\bmean\b|\bavg\b", re.I)
_COUNT = re.compile(r"건수|개수|몇\s*(?:건|개|명|번|곳)|\bcount\b|how many", re.I)
_VERSUS = re.compile(r"(?:전월|전년|전분기|전기|지난\s*달|전주|직전\s*(?:달|월|분기|해))\s*대비|month[- ]over[- ]month|year[- ]over[- ]year"
                     r"|\bMoM\b|\bYoY\b", re.I)
_WEEKLY = re.compile(r"주별|주간|매주|주차|\bweekly\b|\bper week\b", re.I)
_RATE = re.compile(r"[률율]|퍼센트|%|\brate\b", re.I)


def asked_plan(question, plan):
    """The plan's calculation made the one the question names: 합계 순위 read as a mean is ranked by the sum again,
    and 전월 대비 over months grouped by period is each month's change, not its total."""
    calc, said = plan.table, []
    words = [kind for kind, pattern in (("sum", _SUM), ("mean", _MEAN), ("count", _COUNT)) if pattern.search(question)]
    if len(words) == 1 and words[0] in {"sum", "mean"} and calc.aggregate in {"sum", "mean"} and calc.measure \
            and calc.aggregate != words[0] and calc.then == "none":
        calc, said = calc.model_copy(update={"aggregate": words[0]}), [{"sum": "합계", "mean": "평균"}[words[0]]]
    if _VERSUS.search(question) and calc.versus_previous == "none" and (
            calc.period not in {"none", "weekday"} or calc.group_by == [SHEET]):  # month sheets, one per period
        rate = bool(_RATE.search(_VERSUS.split(question, 1)[-1]))
        calc, said = calc.model_copy(update={"versus_previous": "rate" if rate else "difference"}), [*said, "전기 대비"]
    if calc.period == "weekday" and _WEEKLY.search(question) and not re.search(r"요일|weekday", question, re.I):
        calc, said = calc.model_copy(update={"period": "week"}), [*said, "주(週)별"]  # 주별 dates: weeks, not 월~일
    if not said:
        return plan
    return plan.model_copy(update={"table": calc, "method": f"{plan.method} (질문대로 {'·'.join(said)} 기준으로 계산)"})


def period_problem(question, calc, table=None):
    """전월 대비 asked of a plan with no period to compare, or 시작·마지막 값 read as max - min: told back."""
    if (_ENDS_ASKED.search(question) and calc.aggregate in {"range", "max", "min"} and not calc.group_by
            and calc.versus_previous == "none"):  # max - min is not the last value against the first
        return ("The question compares the series' first and last values, not its largest and smallest: group_by the "
                "date or month column, aggregate sum, pick all, order none; code compares the first group with the last.")
    if table is not None and (problem := sheets_problem(question, table, calc)):  # 2024년보다 2025년, both summed
        return problem
    if _VERSUS.search(question) and calc.versus_previous == "none" and calc.period in {"none", "weekday"} \
            and SHEET not in calc.group_by:  # 전월 대비 over month sheets grouped by sheet
        return ("The question asks the change from the previous period, but the plan totals one span: group_by the "
                "date column with period month (or quarter, year) and versus_previous difference (rate for a percent).")
    return None


def range_cited(answer, cells, table, calc, kept, limit=20):
    """A range the question names is shown by the cells the figures were read from: '기말재고!D6:D10 합계' cites
    D6 … D10, not 0 cells; '중앙 창고만' cites 중앙 창고's rows, not the others the filter left out."""
    if not cells:
        return answer
    from app.agent.query.gpt_calc_planner import column_name
    from app.agent.query.metric_observation_render import _evidence
    wanted = {calc.measure, *calc.group_by, *(item.column for item in calc.filters)}
    columns = {column.id for column in table.columns if column_name(column) in wanted}
    rows, shown = set(kept), {item.reference for item in answer.evidence}
    found = [cell for cell in cells.values() if cell.sheet_name == table.sheet_name and cell.address not in shown
             and (place := coordinate_from_string(cell.address.replace("$", "")))[1] in rows and place[0] in columns]
    return answer.model_copy(update={"evidence": [*answer.evidence, *(_evidence(cell) for cell in found[:limit])]})
