import pytest

from finder.needle import Needle


@pytest.mark.parametrize("text", ["1499", "1,499.00", "1 499,00 €", "1 499 €", "₹ 1499", "Price: 1.499,00", "x 1499."])
def test_number_needle_matches_formats(text):
    assert Needle("1499").search(text), text


@pytest.mark.parametrize("text", ["14.99", "14999", "21499", "1499.50", "1,4995", "a.1499"])
def test_number_needle_rejects_lookalikes(text):
    assert not Needle("1499").search(text), text


def test_decimal_needle():
    assert Needle("19.99").search("only 19,99 €")
    assert Needle("€19.99").search("19.99")
    assert not Needle("19.99").search("19.999")
    assert not Needle("19.99").search("119.99")


def test_trailing_zero_decimals_are_optional():
    assert Needle("19.90").search("19.9") and Needle("19.9").search("19,90")
    assert not Needle("19.9").search("19.99")


def test_formatted_needle_is_understood():
    assert Needle("1,499.00").search("1499")
    assert Needle("₹ 1 499").search("1499")


def test_text_needle_ignores_case_and_spacing():
    assert Needle("Oversized Polo").search("The oversized   POLO shirt")
    assert not Needle("Oversized Polo").search("polo")


@pytest.mark.parametrize("bad", ["", "   ", "19", "ab", "5"])
def test_dangerous_needles_are_refused(bad):
    with pytest.raises(ValueError):
        Needle(bad)


def test_matches_scalar():
    needle = Needle("1499")
    assert needle.matches_scalar(1499) and needle.matches_scalar(1499.0) and needle.matches_scalar("1499.00")
    assert not needle.matches_scalar(149900)
    assert not needle.matches_scalar(True) and not needle.matches_scalar(None) and not needle.matches_scalar([1499])
