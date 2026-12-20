import pytest

from agents import numbers
from agents.numbers import turned_around, unknown_numbers

FACTS = "Close: 2540.00 INR. RSI (14 days): 45.32. Compared with the 50-day average: -3.18%"


@pytest.mark.parametrize(
    "text, unknown",
    [
        ("It closed at 2,540 with an RSI of 45.3.", []),
        ("It is about 3% below its 50-day average.", []),
        ("The RSI is 45.4.", [45.4]),
        ("It may reach 3,000.", [3000]),
        ("No figures here.", []),
        ("It moved 14% more.", [14]),  # 14 is a number of days in the facts, not a percentage
        ("It is 3.2 percent below.", []),
    ],
)
def test_unknown_numbers(text, unknown):
    assert unknown_numbers(text, FACTS) == unknown


@pytest.mark.parametrize(
    "text, wrong",
    [
        ("Support is 4.31% below the price.", []),
        ("The price is 4.31% above support.", ["4.31% above"]),
        ("It is about 9% higher than the average.", []),
        ("It is about 9% lower than the average.", ["9.0% below"]),
        ("It moved 4.31% in total.", []),
        ("It grew by 4.31%.", ["4.31% above"]),
        ("There was a decline of 8.86 percent.", ["8.86% below"]),
        ("It rose 8.86% and is down 4.31%.", []),
        ("The biggest fall was 12.71%.", []),  # this figure has no direction in the facts
    ],
)
def test_turned_around(text, wrong):
    assert turned_around(text, "Support: 4.31% below. Average: 8.86% above") == wrong


@pytest.mark.parametrize("company, text, unknown", [
    ("ZX-70 Company", "ZX-70 Company grew. ZX 70's sales rose.", []),
    ("ZX-70 Company", "ZX-70 grew by 70%.", [70]),  # only the name is allowed, not its number
    ("7Q Company", "7Q grew, and it has $7Q or 7 shops.", [7, 7]),
    ("80 Lanterns Limited", "80 Lanterns grew.", []),
    ("80 Lanterns Limited", "Sales grew by 80.", [80]),
    ("Studio 91", "Studio 91 grew by 91.5%.", [91.5]),
    ("Fake Motors", "Fake Motors grew by 5%.", [5]),
])
def test_a_number_in_the_company_name_is_not_a_figure(company, text, unknown):
    assert numbers.unknown_numbers(numbers.without_name(text, company), "no figures here") == unknown
