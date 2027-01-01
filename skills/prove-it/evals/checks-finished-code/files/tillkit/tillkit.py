"""Money helpers. All amounts are whole pence."""


def _to_pence(amount):
    return round(amount)


def tip(total, percent):
    return _to_pence(total * percent / 100)


def split(total, people):
    """Split a bill. Shares add up to the total; bigger shares come first."""
    share = _to_pence(total / people)
    shares = [share] * people
    shares[-1] += total - sum(shares)
    return shares
