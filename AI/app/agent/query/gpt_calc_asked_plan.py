"""The calculation the question names, made by the plan GPT chose: 합계 asked of a mean, 전월 대비 of totals, 주별 of days.

"지역별 합계 순위" read as a mean is ranked by the sum again; 전월 대비 over months grouped by period is each month's
change, not its total; 주별 over a date column is its weeks (2024-W05), whether GPT grouped the dates by day of
the week or not at all. Only a plan the question words settle is changed, and the method says so.
"""
import re

from app.agent.query.gpt_calc_scope_checks import _VERSUS
from app.agent.query.gpt_calc_stacked import SHEET

_SUM = re.compile(r"합계|총합|총액|합산|총\s*[가-힣A-Za-z]|\bsum\b|\btotal\b", re.I)
_MEAN = re.compile(r"평균|\baverage\b|\bmean\b|\bavg\b", re.I)
_COUNT = re.compile(r"건수|개수|몇\s*(?:건|개|명|번|곳)|\bcount\b|how many", re.I)
_WEEKLY = re.compile(r"주별|주간|매주|주차|\bweekly\b|\bper week\b|\bby week\b", re.I)
_DAILY = re.compile(r"요일|일별|날짜별|일자별|\bweekday\b|\bdaily\b|\bper day\b", re.I)
_RATE = re.compile(r"[률율]|퍼센트|%|\brate\b", re.I)


def asked_plan(question, plan, table=None):
    calc, said = plan.table, []
    words = [kind for kind, pattern in (("sum", _SUM), ("mean", _MEAN), ("count", _COUNT)) if pattern.search(question)]
    if len(words) == 1 and words[0] in {"sum", "mean"} and calc.aggregate in {"sum", "mean"} and calc.measure \
            and calc.aggregate != words[0] and calc.then == "none":
        calc, said = calc.model_copy(update={"aggregate": words[0]}), [{"sum": "합계", "mean": "평균"}[words[0]]]
    if _VERSUS.search(question) and calc.versus_previous == "none" and (
            calc.period not in {"none", "weekday"} or calc.group_by == [SHEET]):  # month sheets, one per period
        rate = bool(_RATE.search(_VERSUS.split(question, 1)[-1]))
        calc, said = calc.model_copy(update={"versus_previous": "rate" if rate else "difference"}), [*said, "전기 대비"]
    if calc.period in {"none", "weekday"} and _WEEKLY.search(question) and not _DAILY.search(question) \
            and _dated_group(table, calc):  # 주별 dates: weeks, not 월~일 nor each day
        calc, said = calc.model_copy(update={"period": "week"}), [*said, "주(週)별"]
    if not said:
        return plan
    return plan.model_copy(update={"table": calc, "method": f"{plan.method} (질문대로 {'·'.join(said)} 기준으로 계산)"})


def _dated_group(table, calc):
    """The plan groups by one column of dates: a weekday plan always does; a plan with no period, when its column does."""
    if calc.period == "weekday":
        return True
    if table is None or len(calc.group_by) != 1:
        return False
    from app.agent.query.gpt_calc_planner import column_name
    from app.agent.query.gpt_calc_values import as_day
    wanted = " ".join(calc.group_by[0].split()).casefold()
    column = next((column for column in table.columns if wanted in {" ".join(column_name(column).split()).casefold(),
                                                                    column.id.casefold()}), None)
    values = [row.values.get(column.id) for row in table.rows[:50]] if column else []
    return bool(values) and all(as_day(value) for value in values if value not in (None, ""))
