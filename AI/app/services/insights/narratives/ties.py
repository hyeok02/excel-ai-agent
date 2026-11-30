"""Items sharing the largest or smallest value are named together: 'A·B(20)이 함께 가장 많고', never A alone."""


def leaders(pairs, highest=True):
    """(names tied at the largest value, or the smallest, in their order; that value) of (name, value) pairs."""
    pairs = list(pairs)
    best = (max if highest else min)(value for _, value in pairs)
    return [name for name, value in pairs if abs(value - best) <= 1e-9 * max(1.0, abs(best))], best


def named(names, shown):
    """'개발팀·영업팀(20)' for the names sharing one value shown once."""
    return f"{'·'.join(str(name) for name in names)}({shown})"


def together(names):
    return "함께 " if len(names) > 1 else ""
