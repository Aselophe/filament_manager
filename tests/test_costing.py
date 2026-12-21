"""Fonctions pures de calcul : répartition des frais et arrondi au centime."""
from fractions import Fraction

from app.costing import allocate_fees, round_cents


def test_allocate_fees_prorata_and_exact_sum():
    assert allocate_fees(300, [1000, 1000, 1000]) == [100, 100, 100]
    assert allocate_fees(100, [1000, 2000]) == [33, 67]
    shares = allocate_fees(1000, [1999, 2499, 999, 1])
    assert sum(shares) == 1000


def test_allocate_fees_ties_go_to_first_and_zero_prices_split_equally():
    assert allocate_fees(100, [1, 1, 1]) == [34, 33, 33]
    assert allocate_fees(10, [0, 0]) == [5, 5]
    assert allocate_fees(0, [500, 700]) == [0, 0]
    assert allocate_fees(500, []) == []


def test_round_cents_half_up_away_from_zero():
    assert round_cents(Fraction(5, 2)) == 3
    assert round_cents(Fraction(-5, 2)) == -3
    assert round_cents(Fraction(249, 100)) == 2
    assert round_cents(Fraction(1, 3)) == 0
    assert round_cents(Fraction(0)) == 0
