"""Hand-checkable null distributions, clustering, weighting and Holm family integrity."""

from dataclasses import replace

import pytest

from mafin.analysis.inference import (
    condition_name,
    holm_adjust,
    paired_permutation,
    secondary_contrasts,
    secondary_family,
)
from mafin.analysis.scoring import GATES, CaseScore, ScoringError


def score(case, portfolio, arm, exact, repetition=1):
    return CaseScore(case, portfolio, arm, repetition, "ok", dict.fromkeys(GATES, exact), ())


def test_exact_test_swaps_whole_portfolios_not_variants_or_repetitions():
    # Four identical positive cases, but only TWO independent sign choices: p=2/4.
    left = [score(f"c{i}", f"p{i//2}", "a", True, r) for i in range(4) for r in (1, 2, 3)]
    right = [replace(s, arm="b", gates=dict.fromkeys(GATES, False)) for s in left]
    result = paired_permutation(left, right)
    assert result["difference"] == 1 and result["p_value"] == 0.5
    assert (result["cases"], result["portfolios"], result["draws"]) == (4, 2, 4)
    assert result["mode"] == "exact"


def test_repetitions_are_averaged_and_cases_not_portfolios_receive_equal_weight():
    # p0 contributes two +0.5 case differences, p1 one -1: observed mean zero.
    left = [score(f"c{i}", "p0", "a", r == 1, r) for i in range(2) for r in (1, 2)]
    right = [replace(s, arm="b", gates=dict.fromkeys(GATES, False)) for s in left]
    left += [score("c2", "p1", "a", False)]
    right += [score("c2", "p1", "b", True)]
    result = paired_permutation(left, right)
    assert result["difference"] == 0 and result["p_value"] == 1


def test_monte_carlo_is_seeded_and_p_never_becomes_zero():
    left = [score(f"c{i}", f"p{i}", "a", True) for i in range(20)]
    right = [replace(s, arm="b", gates=dict.fromkeys(GATES, False)) for s in left]
    first = paired_permutation(left, right, draws=99, seed=2)
    assert first == paired_permutation(left, right, draws=99, seed=2)
    assert first["mode"] == "monte_carlo" and first["draws"] == 99
    assert first["p_value"] == (first["extreme"] + 1) / 100 > 0


def test_zero_differences_and_citation_sensitivity():
    left = [score("c", "p", "a", True)]
    right = [replace(left[0], arm="b", gates={**left[0].gates, "citations": False})]
    assert paired_permutation(left, right)["difference"] == 1
    result = paired_permutation(left, right, metric="exact_without_citations")
    assert result["difference"] == 0 and result["p_value"] == 1


def test_malformed_pairing_is_rejected_and_exclusions_are_explicit():
    left, right = [score("c", "p", "a", True)], [score("c", "p", "b", False)]
    with pytest.raises(ScoringError, match="duplicate"):
        paired_permutation(left * 2, right)
    with pytest.raises(ScoringError, match="portfolio identity"):
        paired_permutation(left, [replace(right[0], portfolio_id="other")])
    result = paired_permutation(left + [score("extra", "p2", "a", True)], right)
    assert result["excluded_cases"] == ["extra"]


def test_holm_is_monotone_handles_ties_and_clamps_at_one():
    assert holm_adjust({"C": 0.04, "A": 0.01, "D": 0.5, "B": 0.04}) == {
        "C": 0.12, "A": 0.04, "D": 0.5, "B": 0.12,
    }
    assert holm_adjust({"A": 0.8, "B": 0.9}) == {"A": 1, "B": 1}


@pytest.mark.parametrize("values", [{}, {"x": float("nan")}, {"x": -0.1}, {"x": 1.1}])
def test_invalid_p_values_cannot_enter_a_family(values):
    with pytest.raises(ScoringError):
        holm_adjust(values)


def family_scores():
    conditions = {c for _, a, b, _ in secondary_contrasts() for c in (a, b)}
    return {c: [score("case", "portfolio", c, True)] for c in conditions}


def test_complete_frozen_family_and_contrast_directions():
    contrasts = secondary_contrasts()
    assert [c[0] for c in contrasts] == [f"S{i:02}" for i in range(1, 13)]
    assert contrasts[0] == ("S01", condition_name("b3h"), condition_name("b1"),
                            "exact_without_citations")
    assert contrasts[9][1] == condition_name("b1", model="glm-5.3-flash")
    result = secondary_family(family_scores())
    assert result["family_size"] == 12 and len(result["tests"]) == 12
    assert all(test["holm_p_value"] == 1 for test in result["tests"])
    assert result["intervals_are_simultaneous"] is False


def test_missing_conditions_or_repetitions_block_the_entire_family():
    scores = family_scores()
    del scores[condition_name("b2", 2)]
    with pytest.raises(ScoringError, match="11 frozen conditions"):
        secondary_family(scores)
    scores = family_scores()
    scores[condition_name("b1")].append(replace(scores[condition_name("b1")][0], repetition=2))
    with pytest.raises(ScoringError, match="coverage"):
        secondary_family(scores)
