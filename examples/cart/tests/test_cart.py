import cart
import pytest


def test_total():
    assert cart.total([1000, 250]) == 1250


def test_discount_rounds_half_up():
    assert cart.discounted([999], percent=50) == 500


@pytest.mark.parametrize("percent", [-1, 101])
def test_discount_rejects_impossible_percentages(percent):
    with pytest.raises(ValueError):
        cart.discounted([1000], percent=percent)
