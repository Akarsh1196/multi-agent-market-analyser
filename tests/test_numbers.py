import pytest

from agents.numbers import unknown_numbers

FACTS = "Close: 2540.00 INR. RSI (14 days): 45.32. Compared with the 50-day average: -3.18%"


@pytest.mark.parametrize(
    "text, unknown",
    [
        ("It closed at 2,540 with an RSI of 45.3.", []),
        ("It is about 3% below its 50-day average.", []),
        ("The RSI is 45.4.", [45.4]),
        ("It may reach 3,000.", [3000]),
        ("No figures here.", []),
    ],
)
def test_unknown_numbers(text, unknown):
    assert unknown_numbers(text, FACTS) == unknown
