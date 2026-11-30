"""A sentence after a question that only says how to answer it is part of that question, not another one.

"그래놀라 다음으로 판매금액이 큰 품목은 뭐야? 품목과 금액을 알려줘." asks one thing: the second sentence names what
the first answer shows (품목, 금액 of 판매금액). "매출 합계는? 고객 수를 알려줘." names something new and stays two.
"""
import re

_TELL = re.compile(r"\s*(?P<body>.+?)\s*(?:을|를|도|만)?\s*(?:같이|함께|모두|전부|다|각각)?\s*"
                   r"(?:알려\s*(?:줘|주세요|줄래)|보여\s*(?:줘|주세요)|말해\s*(?:줘|주세요)|적어\s*(?:줘|주세요))\s*[.!。]*\s*")
_GENERIC = {"이름", "값", "금액", "수치", "순위", "근거", "단위"}  # what any answer shows


def answer_shape(before, after):
    """True when ``after`` (up to its own end) only asks to show what ``before`` asks about."""
    told = _TELL.fullmatch(re.split(r"[?？;；\n]", after, maxsplit=1)[0])
    if not told or re.search(r"\d", told["body"]):
        return False
    words = [re.sub(r"(?:을|를|도|만|은|는)$", "", word) for word in
             re.split(r"(?<=\S)(?:과|와)\s+|\s*,\s*|\s+및\s+|\s+", told["body"].strip()) if word]
    return 0 < len(words) <= 4 and all(word in _GENERIC or len(word) <= 8 and word in before for word in words)
