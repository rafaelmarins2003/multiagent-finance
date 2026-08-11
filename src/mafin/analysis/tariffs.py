"""Tarifas por token, carregadas de arquivo versionado.

Defeito D4: o script anterior omitia `nemotron-3-super` de sua tabela de preços
e descartava silenciosamente os tokens desse modelo do custo total. Aqui, um
modelo sem tarifa aborta o cálculo.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_TARIFF_PATH = Path("config/tariffs.toml")
SOURCE_KINDS = {"model_owner", "reseller"}


class TariffError(RuntimeError):
    """Erro de configuração ou de cobertura da tabela de tarifas."""


class UnpricedModelError(TariffError):
    """Um modelo presente nos traces não tem tarifa declarada."""


@dataclass(frozen=True)
class Tariff:
    model: str
    input_usd_per_mtok: float
    output_usd_per_mtok: float
    source_url: str
    source_kind: str
    accessed: str
    note: str = ""

    def cost_usd(self, input_tokens: int, output_tokens: int) -> float:
        return (
            input_tokens * self.input_usd_per_mtok + output_tokens * self.output_usd_per_mtok
        ) / 1_000_000


@dataclass(frozen=True)
class TariffTable:
    version: str
    scenario: str
    description: str
    entries: dict[str, Tariff]
    path: Path

    def require_models(self, models: set[str]) -> None:
        missing = sorted(models - set(self.entries))
        if missing:
            raise UnpricedModelError(
                f"Modelos sem tarifa em {self.path} (cenário {self.scenario!r}): "
                f"{', '.join(missing)}. Declare a tarifa ou remova o modelo do experimento; "
                "descartar tokens sem preço subestima o custo do braço que os consome."
            )

    def cost_usd(self, model: str, input_tokens: int, output_tokens: int) -> float:
        try:
            tariff = self.entries[model]
        except KeyError:
            raise UnpricedModelError(f"Modelo sem tarifa declarada: {model!r}") from None
        return tariff.cost_usd(input_tokens, output_tokens)

    def reseller_models(self) -> list[str]:
        return sorted(
            model for model, tariff in self.entries.items() if tariff.source_kind == "reseller"
        )

    def caption_note(self, models: set[str] | None = None) -> str:
        """Nota de legenda, incluindo o aviso obrigatório sobre revendedores."""
        selected = sorted(models) if models else sorted(self.entries)
        note = (
            "Estimativa contrafactual a partir das tarifas públicas por token "
            f"(tabela {self.version}, cenário {self.scenario})."
        )
        resellers = [model for model in selected if self.entries[model].source_kind == "reseller"]
        if resellers:
            note += (
                " Para " + ", ".join(resellers) + ", a tarifa vem de listing de revendedor, "
                "não do provedor do modelo."
            )
        return note

    def as_provenance(self) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "version": self.version,
            "scenario": self.scenario,
            "description": self.description,
            "models": {
                model: {
                    "input_usd_per_mtok": tariff.input_usd_per_mtok,
                    "output_usd_per_mtok": tariff.output_usd_per_mtok,
                    "source_url": tariff.source_url,
                    "source_kind": tariff.source_kind,
                    "accessed": tariff.accessed,
                }
                for model, tariff in sorted(self.entries.items())
            },
        }


def _tariff_from_entry(entry: dict[str, Any], path: Path) -> Tariff:
    required = (
        "model",
        "input_usd_per_mtok",
        "output_usd_per_mtok",
        "source_url",
        "source_kind",
        "accessed",
    )
    missing = [field for field in required if field not in entry]
    if missing:
        raise TariffError(f"Entrada de tarifa incompleta em {path}: faltam {', '.join(missing)}.")
    if entry["source_kind"] not in SOURCE_KINDS:
        raise TariffError(
            f"source_kind inválido em {path}: {entry['source_kind']!r}. "
            f"Use um de {', '.join(sorted(SOURCE_KINDS))}."
        )
    return Tariff(
        model=entry["model"],
        input_usd_per_mtok=float(entry["input_usd_per_mtok"]),
        output_usd_per_mtok=float(entry["output_usd_per_mtok"]),
        source_url=entry["source_url"],
        source_kind=entry["source_kind"],
        accessed=str(entry["accessed"]),
        note=entry.get("note", ""),
    )


def load_tariffs(
    path: str | Path = DEFAULT_TARIFF_PATH,
    *,
    scenario: str = "default",
) -> TariffTable:
    path = Path(path)
    if not path.exists():
        raise TariffError(f"Arquivo de tarifas não encontrado: {path}")
    data = tomllib.loads(path.read_text(encoding="utf-8"))

    entries = {}
    for entry in data.get("models", []):
        tariff = _tariff_from_entry(entry, path)
        if tariff.model in entries:
            raise TariffError(f"Tarifa duplicada para {tariff.model!r} em {path}.")
        entries[tariff.model] = tariff
    if not entries:
        raise TariffError(f"Nenhuma tarifa declarada em {path}.")

    description = data.get("description", "")
    scenarios = data.get("scenarios", {})
    if scenario != "default":
        if scenario not in scenarios:
            available = ", ".join(["default", *sorted(scenarios)])
            raise TariffError(f"Cenário desconhecido: {scenario!r}. Disponíveis: {available}.")
        selected = scenarios[scenario]
        description = selected.get("description", description)
        for model, overrides in selected.get("overrides", {}).items():
            if model not in entries:
                raise TariffError(
                    f"Cenário {scenario!r} sobrescreve modelo não declarado: {model!r}."
                )
            base = entries[model]
            entries[model] = Tariff(
                model=model,
                input_usd_per_mtok=float(
                    overrides.get("input_usd_per_mtok", base.input_usd_per_mtok)
                ),
                output_usd_per_mtok=float(
                    overrides.get("output_usd_per_mtok", base.output_usd_per_mtok)
                ),
                source_url=overrides.get("source_url", base.source_url),
                source_kind=overrides.get("source_kind", base.source_kind),
                accessed=str(overrides.get("accessed", base.accessed)),
                note=overrides.get("note", base.note),
            )

    return TariffTable(
        version=str(data.get("version", "unversioned")),
        scenario=scenario,
        description=description,
        entries=entries,
        path=path,
    )


def scenario_names(path: str | Path = DEFAULT_TARIFF_PATH) -> list[str]:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    return ["default", *sorted(data.get("scenarios", {}))]
