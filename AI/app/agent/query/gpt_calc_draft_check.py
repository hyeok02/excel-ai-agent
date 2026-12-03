"""Whether every number in GPT's own answer is a source value it saw, or one step of arithmetic on two.

A draft the validator could not tie to cited cells is shown only when its numbers are recomputed
here: 66 next to 849 and 783 is 849-783, 84.61% next to 58,620,101 and 69,281,437 is their ratio.
A number nothing produces (999 beside a cell holding 120) keeps the draft hidden.
"""
import re
from bisect import bisect_left
from itertools import permutations

from app.agent.query.references import normalize_reference

MAX_VALUES = 400
# A minus is a sign however it is written: '잔액은-120원' (a word right before it), '마이너스 120', '△120', '▼120'.
_NUMBER = re.compile(r"(?P<sign>(?:마이너스|minus)\s*|(?<![A-Za-z\d.])[-−△▼])(?P<signed>\d[\d,]*(?:\.\d+)?)"
                     r"|(?<![A-Za-z가-힣\d.])(?P<size>\d[\d,]*(?:\.\d+)?)", re.I)  # 100-999: both read, 999 unsigned
# A range's hyphen sits right after an amount's unit (100원-999원, 5%-8%, 30kg-45kg); after a period or a place
# ('1월 -120원', '1분기-120원', '1위 -120원') or after a space ('1,000원 -120원'), the hyphen is the next value's minus.
_AMOUNT_BEFORE = re.compile(r"\d ?(?!(?:년|월|일|분기|반기|주|주차|시|분|초|차|회|위|등|번째|개월|년도)$)"
                            r"(?:[가-힣]{1,3}|%|[A-Za-z$€£¥₩]{1,3})$")
# 5% and the 5 of '5~8%' (a range writing its unit once, at its end) are percents, not list numbers.
_PERCENT_AFTER = re.compile(r"\s*(?:(?:~|～|-|–|—|→|에서|부터|내지|to)\s*[-−]?\d[\d,]*(?:\.\d+)?\s*)?(?:%|퍼센트|프로)", re.I)
_UNIT = re.compile(r"\s*(?:년|월|일|위|번째|개월|분기|시|분|차)")


def source_values(execution):
    values = []
    for step in getattr(execution, "steps", []) or []:
        for item in (step.result.evidence if step.result else []):
            if isinstance(item.value, (int, float)) and not isinstance(item.value, bool):
                values.append(float(item.value))
    return list(dict.fromkeys(values))[:MAX_VALUES]


def source_references(execution):
    return {normalize_reference(item.reference) for step in getattr(execution, "steps", []) or []
            for item in (step.result.evidence if step.result else []) if item.reference}


def cites_only_seen_cells(evidence, references):
    """A draft citing a cell it was never shown (Z999) is not shown, whatever its numbers."""
    for reference in evidence:
        sheet, _, cells = str(reference).rpartition("!")
        first = f"{sheet}!{cells.split(':')[0]}" if sheet else reference
        if normalize_reference(first) not in references and normalize_reference(reference) not in references:
            return False
    return True


def _candidates(values):
    yield from values
    for a, b in permutations(values, 2):
        yield a - b
        yield a + b
        if b:
            yield a / b
            yield a / b * 100
            yield (a - b) / b * 100


def numbers_hold(text, values):
    """True when each number written in ``text`` is a value or one operation on two values."""
    found = []
    for match in _NUMBER.finditer(text):
        rest = text[match.end():]
        if _UNIT.match(rest):
            continue  # a date, an ordinal or a period, not a figure
        raw = (match.group("signed") or match.group("size")).replace(",", "")
        # '영업손익−120원', '잔액은-120원', '마이너스 120', '△120': a sign. A hyphen right after an amount and its
        # unit ('100원-999원', '5%-8%') joins two figures: a range, not a minus.
        joined = match.group("sign") in {"-", "−"} and _AMOUNT_BEFORE.search(text[:match.start()])
        value = -float(raw) if match.group("sign") and not joined else float(raw)
        if value.is_integer() and 0 <= value <= 10 and not _PERCENT_AFTER.match(rest):
            continue  # a count of listed items or a list number; 5% is a figure, checked like any other
        decimals = len(raw.partition(".")[2])
        found.append((value, 0.5 * 10 ** -decimals + 1e-9 * abs(value)))
    if not found:
        return True
    signed = sorted(_candidates(values))
    sizes = sorted(abs(value) for value in signed)
    # '120 감소' is told by its word, so its size is checked; '-120' wrote a sign, and the sign must hold too:
    # a cell holding 120 is no -120, though 1,080 - 1,200 is.
    return all(_near(signed, value, tolerance) if value < 0 else _near(sizes, value, tolerance)
               for value, tolerance in found)


def _near(pool, value, tolerance):
    at = bisect_left(pool, value - tolerance)
    return at < len(pool) and pool[at] <= value + tolerance
