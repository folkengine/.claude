from parcelo.services.shipments import price


def test_bands():
    assert price(90, "standard", "GB") == 285
    assert price(900, "express", "GB") == 664
    assert price(900, "standard", "FR") == 872
