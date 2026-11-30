"""What the question asks of computed figures: the changes among totals, every tie, both ends of a series.

"전월 대비 가장 많이 늘어난 달" asks the largest change, so a plan listing each month's total beside each change is
picked among its changes only; two changes of 440 are both the largest. "시작 값과 마지막 값 기준으로 비교" asks
the first and the last group and the change between them, not every month listed.
"""
import ast
import re

from app.agent.query.gpt_calc_cells import _REFERENCE

_CHANGE = re.compile(r"(?:전월|전년|전분기|전기|지난\s*달|전주|직전|이전)\s*(?:대비|보다)|증가량|증가폭|감소량|감소폭|증감|"
                     r"늘어|늘었|줄어|줄었|month[- ]over[- ]month|year[- ]over[- ]year|\bMoM\b|\bYoY\b|\bincrease\b|"
                     r"\bdecrease\b|\bgrowth\b", re.I)
_ENDS = re.compile(r"(?:시작|처음|최초|첫)\s*(?:값|달|월|해|시점|기간)?\s*(?:과|와|및|부터|에서)?.{0,20}?"
                   r"(?:마지막|최종|끝)|\b(?:first|start(?:ing)?)\b.{0,30}\b(?:last|end(?:ing)?|final)\b", re.I)


def kept_items(question, keep, threshold, computed):
    """The computed (item, (value, used)) pairs that answer the question, ties of max or min included."""
    if keep in {"above", "below"} and threshold is not None:  # "60%를 넘은 해"
        return [(item, found) for item, found in computed if (found[0] > threshold if keep == "above" else found[0] < threshold)]
    if keep not in {"max", "min"}:
        return [(item, found) for item, found in computed if keep == "all" or keep == "positive" and found[0] > 0
                or keep == "negative" and found[0] < 0 or keep in {"above", "below"}]
    among = computed
    if _CHANGE.search(question) and 0 < len(changed := [pair for pair in computed if _subtracts(pair[0].expression)]) \
            < len(computed):  # each month's total listed beside each change: the change is what is ranked
        among = changed
    best = (max if keep == "max" else min)(value for _, (value, _) in among)
    return [pair for pair in among if abs(pair[1][0] - best) < 1e-9]  # 440 and 440: both the largest


def ends(question, calc, result):
    """((first label, value), (last label, value)) when the question compares a series' two ends; else None."""
    if not _ENDS.search(question) or len(result.grouped) != 1 or len(result.groups) < 3 or calc.pick != "all" \
            or calc.order != "none" or calc.versus_previous != "none" or calc.change or calc.share:
        return None
    (first, a, _), (last, b, _) = result.groups[0], result.groups[-1]
    return (first, a), (last, b)


def _subtracts(expression):
    try:
        tree = ast.parse(_REFERENCE.sub("x", expression).replace("^", "**"), mode="eval")
    except SyntaxError:
        return False
    return any(isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub) for node in ast.walk(tree))
