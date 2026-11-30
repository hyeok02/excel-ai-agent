import re
from app.agent.writeback.derived_values import authorize_value
from app.agent.writeback.models import WritebackChange
from app.agent.writeback.related_cells import dedupe_related, related_cells, sheet_columns
from app.agent.writeback.references import (
    expand_reference,
    key,
)
from app.agent.writeback.value_authorization import as_number, stated_current_value
from app.agent.writeback.cell_lookup import CellLookup
from app.agent.writeback.display_values import with_displays
from app.agent.writeback.rule_execution import RuledTargets
from app.agent.writeback.target_authorization import TargetAuthorization
from app.agent.writeback.target_syntax import formula_spans

FORBIDDEN_FORMULA = re.compile(
    r"(?:\[|https?://|\\\\|\||\b(?:WEBSERVICE|HYPERLINK|RTD|CALL|REGISTER\.ID|EXEC)\s*\()",
    re.IGNORECASE,
)


def validate_changes(drafts, available, data_index, instruction: str, ruled: bool = False):
    changes, risks, seen = [], [], set()
    # Ruled cells were chosen by a source-checked rule; only their values need the request.
    authorization = ruled if isinstance(ruled, RuledTargets) else RuledTargets(instruction) if ruled else TargetAuthorization(instruction, data_index)
    lookup = CellLookup(data_index)
    sheets = sheet_columns(data_index)
    for draft in drafts:
        references = expand_reference(draft.reference, lookup.bounds[draft.sheet_name])
        if not references:
            risks.append(
                f"{draft.sheet_name}!{draft.reference}: 올바른 셀 또는 범위 주소가 아닙니다."
            )
            continue
        for reference in references:
            _append_change(
                changes, risks, seen, draft, reference, available,
                data_index, authorization, (sheets, lookup),
            )
    risks.extend(authorization.missing_risks(changes))
    return dedupe_related(changes), risks


def _append_change(
    changes, risks, seen, draft, reference, available, data_index, authorization, shared
) -> None:
    cell_key = key(draft.sheet_name, reference)
    cell = available.get(cell_key)
    if cell is None and draft.new_value is not None and (isinstance(authorization, RuledTargets) or cell_key in getattr(
            authorization, "targets", {})):  # a blank cell a checked rule or the request's own address fills
        from app.agent.query.index import IndexedCell
        cell = IndexedCell(draft.sheet_name, reference, None, None, "blank", "General")
    if cell is None:
        risks.append(f"{draft.sheet_name}!{reference}: 원본에서 확인할 수 없는 셀입니다.")
        return
    formula = _formula_value(draft.new_value)
    if cell.formula and formula is None:
        risks.append(
            f"{draft.sheet_name}!{reference}: 수식 셀은 명시적인 새 수식으로만 변경할 수 있습니다."
        )
        return
    instruction, target_risk = authorization.instruction_for(cell)
    if target_risk:
        risks.append(f"{draft.sheet_name}!{reference}: {target_risk}")
        return
    if cell_key in seen:
        risks.append(f"{draft.sheet_name}!{reference}: 중복 변경입니다.")
        return
    seen.add(cell_key)
    formula_risk = _formula_risk(formula, instruction)
    if formula_risk:
        risks.append(f"{draft.sheet_name}!{reference}: {formula_risk}")
        return
    copied = getattr(authorization, "copied", {}).get(cell_key)  # 안전재고 D5 → 재고 C5, read from the source row
    derivation, rejection = (copied, None) if copied else authorize_value(cell.value, draft.new_value, instruction, formula)
    if rejection:
        risks.append(f"{draft.sheet_name}!{reference}: {rejection} 제외했습니다.")
        return
    old_value = cell.formula or cell.value
    stated = stated_current_value(instruction, draft.new_value)
    if stated is not None and as_number(old_value) != stated:
        risks.append(
            f"{draft.sheet_name}!{reference}: 요청에 적힌 현재 값 {stated}과 "
            f"원본 값 {old_value}이 달라 제외했습니다."
        )
        return
    if draft.new_value == old_value:
        risks.append(f"{draft.sheet_name}!{reference}: 기존 값과 동일합니다.")
        return
    sheets, lookup = shared
    affected = lookup.affected(cell.sheet_name, reference)
    change_type = "formula" if formula else "clear" if draft.new_value is None else "value"
    payload = draft.model_dump()
    payload["sheet_name"] = cell.sheet_name
    payload["reference"] = reference
    changes.append(with_displays(
        WritebackChange(
            **payload,
            old_value=old_value,
            context_cells=lookup.context(cell),
            change_type=change_type,
            value_type=_value_type(draft.new_value, cell.value_type, change_type),
            affected_cells=affected,
            risk_level=_risk_level(change_type, affected, derivation),
            derivation=derivation,
            related_cells=related_cells(
                sheets, cell.sheet_name, reference, draft.new_value
            ),
        ), cell, lookup))


def _formula_value(value: object) -> str | None:
    if isinstance(value, str) and value.lstrip().startswith("="):
        return value.strip()
    return None


def _formula_risk(formula: str | None, instruction: str) -> str | None:
    if formula is None:
        return None
    if formula.casefold() not in {instruction[start:end].strip().casefold() for start, end in formula_spans(instruction)}:
        return "수식 원문이 요청에 직접 적혀 있지 않아 제외했습니다."
    if len(formula) > 8192:
        return "Excel 수식 최대 길이를 초과했습니다."
    if FORBIDDEN_FORMULA.search(formula):
        return "외부 연결이나 실행 기능이 포함된 수식은 허용하지 않습니다."
    return None


def _value_type(value: object, current_type: str, change_type: str) -> str:
    if change_type == "formula":
        return "formula"
    if change_type == "clear":
        return "blank"
    if current_type in {"date", "datetime"} and isinstance(value, str):
        return current_type
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return "text"


def _risk_level(change_type: str, affected: list[str], derivation: str | None = None) -> str:
    # 계산해서 낸 값은 요청에 숫자가 없어 대상 셀을 값으로 다시 확인할 수 없다.
    if len(affected) > 8:
        return "high"
    if change_type == "formula" or affected or derivation:
        return "medium"
    return "low"
