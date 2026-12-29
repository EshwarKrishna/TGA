from billing import apply_discount


def test_apply_discount():
    assert apply_discount(100.0, 10) == 90.0
    assert apply_discount(50.0, 0) == 50.0
