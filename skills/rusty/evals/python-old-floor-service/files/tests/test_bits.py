from ledgerd import bits


def test_flag_weight():
    assert bits.flag_weight(0b1011) == 3


def test_runs():
    assert bits.runs([1, -2, -3, 4]) == [(1, -2), (-3, 4)]


def test_pair_up_drops_the_checksum_row():
    assert bits.pair_up([1, 2], [3, 4, 99]) == [(1, 3), (2, 4)]
