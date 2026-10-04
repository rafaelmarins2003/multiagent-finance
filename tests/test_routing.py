"""Controle experimental de roteamento (RAF-18).

Estes testes existem para impedir a repetição do defeito D1: B3 resolvia a rota
a partir do ambiente e executou heterogêneo enquanto B4-H executou homogêneo,
de modo que a comparação B3 x B4-H variava debate e roteamento ao mesmo tempo.
"""

import pytest

from mafin.config import (
    BASELINE_NAMES,
    DEBATE_ROLES,
    SPECIALIST_ROLES,
    check_ablation_pair,
    compare_baseline_routes,
    get_baseline_spec,
    resolve_baseline_route,
)
from scripts.run_baselines import format_routes, verify_ablation_pairs


@pytest.fixture
def heterogeneous_env(monkeypatch):
    """Rota heterogênea determinística, independente do .env local."""
    monkeypatch.setenv("TECHNICAL_LLM", "cheap-model")
    monkeypatch.setenv("RISK_LLM", "cheap-model")
    monkeypatch.setenv("SENTIMENT_LLM", "strong-model")
    monkeypatch.setenv("FUNDAMENTAL_LLM", "strong-model")
    monkeypatch.setenv("MACRO_LLM", "strong-model")
    monkeypatch.setenv("MODERATOR_LLM", "strong-model")
    monkeypatch.setenv("BULL_LLM", "debate-model")
    monkeypatch.setenv("BEAR_LLM", "debate-model")


def test_baseline_names_expose_topology_and_route_independently():
    assert set(BASELINE_NAMES) == {
        "r0", "b1", "b2", "x1", "b3h", "b3r", "b3n", "b3i", "b3s", "b4h", "b4r",
    }
    # The M10 interventions vary one factor each, and say which one.
    assert get_baseline_spec("b3n").ablation == "merged_roles"
    assert get_baseline_spec("b3i").ablation == "isolated_evidence"
    assert get_baseline_spec("b3s").ablation == "" and get_baseline_spec("b3s").self_consistency
    assert get_baseline_spec("b3h").ablation == "" and not get_baseline_spec("b3h").enable_debate
    # The external method is a single-agent arm; its refinement is its own dimension.
    assert get_baseline_spec("x1").self_refine is True
    assert get_baseline_spec("x1").topology == "single"
    assert get_baseline_spec("b1").self_refine is False
    # The rule control has no model and no role, so nothing can claim one was called.
    assert get_baseline_spec("r0").topology == "rules"
    assert get_baseline_spec("r0").roles == () and get_baseline_spec("r0").route_kind == "none"
    assert get_baseline_spec("b3h").route_kind == "homogeneous"
    assert get_baseline_spec("b3r").route_kind == "heterogeneous"
    assert get_baseline_spec("b3h").enable_debate is False
    assert get_baseline_spec("b4h").enable_debate is True


def test_retired_b3_baseline_is_rejected_with_the_reason():
    with pytest.raises(ValueError, match="b3h ou b3r"):
        get_baseline_spec("b3")


def test_resolved_route_only_lists_roles_the_baseline_executes(heterogeneous_env):
    without_debate = resolve_baseline_route("b3r")
    with_debate = resolve_baseline_route("b4r")

    assert set(without_debate["roles"]) == {*SPECIALIST_ROLES, "moderator"}
    assert set(with_debate["roles"]) == {*SPECIALIST_ROLES, *DEBATE_ROLES, "moderator"}
    assert resolve_baseline_route("b1", single_model="solo")["roles"] == {"single_llm": "solo"}


def test_debate_ablation_pair_shares_every_common_role(heterogeneous_env):
    """B3-R x B4-R é a ablação limpa de debate: só bull/bear entram."""
    diff = compare_baseline_routes(resolve_baseline_route("b3r"), resolve_baseline_route("b4r"))

    assert diff["shared_role_model_differences"] == {}
    assert diff["debate_differs"] is True
    assert diff["route_kind_differs"] is False
    assert diff["roles_only_in_second"] == sorted(DEBATE_ROLES)
    assert check_ablation_pair("b3r", "b4r", "debate") == []
    assert check_ablation_pair("b3h", "b4h", "debate") == []


def test_route_ablation_pair_keeps_topology_and_changes_models(heterogeneous_env):
    diff = compare_baseline_routes(resolve_baseline_route("b4h"), resolve_baseline_route("b4r"))

    assert diff["debate_differs"] is False
    assert diff["roles_only_in_first"] == []
    assert diff["roles_only_in_second"] == []
    assert diff["shared_role_model_differences"]
    assert check_ablation_pair("b4h", "b4r", "route") == []
    assert check_ablation_pair("b3h", "b3r", "route") == []


def test_homogeneous_baselines_use_one_model_across_every_role():
    b3h = resolve_baseline_route("b3h")
    b4h = resolve_baseline_route("b4h")

    assert len(set(b3h["roles"].values())) == 1
    assert len(set(b4h["roles"].values())) == 1
    assert set(b3h["roles"].values()) == set(b4h["roles"].values())


def test_confounded_pair_is_reported_as_violation(heterogeneous_env):
    """O par publicado no artigo: B3 heterogêneo x B4-H homogêneo."""
    violations = check_ablation_pair("b3r", "b4h", "debate")

    assert violations
    assert any("roteamento difere" in violation for violation in violations)
    assert any("papéis compartilhados" in violation for violation in violations)


def test_pair_that_changes_nothing_is_not_an_ablation():
    assert check_ablation_pair("b4r", "b4r", "debate")
    assert check_ablation_pair("b4h", "b4h", "route")


def test_self_consistency_ablation_pair_is_clean():
    assert check_ablation_pair("b1", "b2", "self_consistency") == []


def test_cli_ablation_check_reports_failures_and_passes_clean_pairs(heterogeneous_env):
    assert verify_ablation_pairs([["b3r", "b4r", "debate"]], single_model="solo") == []

    failures = verify_ablation_pairs([["b3r", "b4h", "debate"]], single_model="solo")
    assert len(failures) == 1
    assert "not a clean debate ablation" in failures[0]

    unknown = verify_ablation_pairs([["b3r", "b4r", "temperatura"]], single_model="solo")
    assert "unknown ablation factor" in unknown[0]


def test_route_listing_prints_every_role_and_model(heterogeneous_env):
    listing = format_routes(
        {
            "b3r": resolve_baseline_route("b3r"),
            "b4r": resolve_baseline_route("b4r"),
        }
    )

    assert "technical" in listing
    assert "cheap-model" in listing
    assert "debate-model" in listing
    assert listing.count("moderator") == 2
