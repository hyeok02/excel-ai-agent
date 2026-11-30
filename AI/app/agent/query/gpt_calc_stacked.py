"""One table per period sheet ('January', 'February', 'March' or '2023', '2024'), read as one table too.

"1분기 거래 건수" counts the rows of every month: the sheets' rows are stacked under the columns they share,
with a 시트 column naming each row's sheet, so one period is still a filter (시트 = January) on the stack.
"""
import re

from app.agent.query.gpt_calc_planner import column_name
from app.agent.query.tabular_catalog_models import QueryColumn, QueryRow, QueryTable

SHEET = "시트"
_ROWS = 1_000_000  # a stacked row is numbered by its sheet's place, then its own row
RECORDS = 20  # rows a sheet holds when it keeps records (transactions), not a few items


def stacked_tables(tables):
    from app.services.insights.narratives.sheet_periods import _period
    largest = {}
    for table in tables:
        if _period(table.sheet_name) and table.columns and table.rows and (
                table.sheet_name not in largest or len(table.rows) > len(largest[table.sheet_name].rows)):
            largest[table.sheet_name] = table
    group = sorted(largest.values(), key=lambda table: _period(table.sheet_name))
    if len(group) < 2 or len({_period(table.sheet_name)[0] for table in group}) != 1 or any(
            len(table.rows) < 2 for table in group):
        return []
    named = [{column_name(column): column for column in table.columns} for table in group]
    shared = [name for name in named[0] if all(name in found for found in named[1:])]
    if len(shared) < 2 or any(len(shared) < 0.8 * len(found) for found in named):
        return []  # sheets of other columns are not the same records
    rows = []
    for place, (table, found) in enumerate(zip(group, named), 1):
        for row in table.rows:
            values = {named[0][name].id: row.values.get(found[name].id) for name in shared}
            formats = {named[0][name].id: row.number_formats.get(found[name].id) for name in shared
                       if row.number_formats.get(found[name].id)}
            rows.append(QueryRow(place * _ROWS + row.row_number, {**values, SHEET: table.sheet_name},
                                 number_formats=formats))
    sheets = [table.sheet_name for table in group]
    column = QueryColumn(id=SHEET, header=SHEET, header_reference="", sample_values=tuple(sheets))
    return [QueryTable(id="stacked:" + "|".join(sheets), sheet_name=" + ".join(sheets), reference=group[0].reference,
                       columns=(*(named[0][name] for name in shared), column), rows=tuple(rows), complete=True,
                       source_kind="stacked" if all(len(table.rows) >= RECORDS or _dated(table) for table in group)
                       else "stacked_items")]


def statement_and_period_tables(tables, index):
    """A statement's row names under an empty header cell, then month sheets read as one table first.

    Sheets of a few undated items ('2023년': 4 products) are compared cell by cell, sheet beside sheet: their stack
    is listed after them, for 월별 합계 or one item over every sheet."""
    from app.agent.query.gpt_calc_pairs import pair_tables
    from app.agent.query.gpt_calc_statements import labeled_tables
    tables = labeled_tables(tables, index)
    stacked = stacked_tables(tables)
    records = [table for table in stacked if table.source_kind == "stacked"]
    items = [table for table in stacked if table.source_kind != "stacked"]
    return [*records, *tables, *items, *pair_tables(tables, index)]  # values beside their names, last



def _dated(table):
    """A sheet of records: one column holds a date on every row (출고 일자), however few the rows."""
    from app.agent.query.gpt_calc_values import as_day
    return any(all(as_day(row.values.get(column.id)) for row in table.rows) for column in table.columns)


_COMPARED = re.compile(r"보다|대비|비교|차이|증감|변화|늘|줄|\b(?:than|versus|vs|compared?)\b", re.I)


def sheets_problem(question, table, calc):
    """'2024년보다 2025년에 줄어든 지역' over the stack: a plan adding both sheets' rows together compares nothing."""
    from app.services.insights.narratives.sheet_periods import _period
    if not str(getattr(table, "source_kind", "")).startswith("stacked") or SHEET in calc.group_by or calc.versus_previous != "none" \
            or calc.across or calc.period not in {"none", "weekday"} or not _COMPARED.search(question):  # by month: apart
        return None
    sheets = next((column.sample_values for column in table.columns if column.id == SHEET), ())
    named = [name for name in sheets if name.casefold() in question.casefold() or (period := _period(name)) and re.search(
        rf"(?<!\d){period[1]}\s*{'년' if period[0] == 'year' else '월'}", question)]
    kept = {item.value.strip() for item in calc.filters if item.column == SHEET and item.op == "eq"}
    if len(named) < 2 or len(kept) == 1:
        return None
    return (f"The question compares the sheets {named}, but the plan adds their rows together: group_by {SHEET} "
            "(with the other column asked), or write kind=cells with each sheet's cells and their difference.")
