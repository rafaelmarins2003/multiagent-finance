import os
from dataclasses import asdict, dataclass
from typing import Any, Literal

from dotenv import load_dotenv

load_dotenv()

OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY")
OLLAMA_API_KEY_CONFIGURED = bool(OLLAMA_API_KEY)
OLLAMA_HOST = os.getenv("OLLAMA_HOST") or (
    "https://ollama.com" if OLLAMA_API_KEY_CONFIGURED else "http://localhost:11434"
)


def is_direct_ollama_cloud() -> bool:
    return OLLAMA_HOST.rstrip("/").endswith("ollama.com")


def normalize_ollama_model(model: str) -> str:
    """Adapt local cloud tags to direct Ollama Cloud API model names."""
    if is_direct_ollama_cloud() and model.endswith(":cloud"):
        return model[: -len(":cloud")]
    return model


DEFAULT_LLM = normalize_ollama_model(
    os.getenv("DEFAULT_LLM") or os.getenv("DEFAULT_MODEL", "granite4.1:8b")
)
DEFAULT_MODEL = DEFAULT_LLM
LOCAL_LLM = normalize_ollama_model(os.getenv("LOCAL_LLM", "granite4.1:8b"))
B4H_LLM = normalize_ollama_model(os.getenv("B4H_LLM", DEFAULT_LLM))
MODEL_ROUTE_PRESET = os.getenv("MODEL_ROUTE_PRESET", "b4r")

BRAVE_SEARCH_API_KEY = os.getenv("BRAVE_SEARCH_API_KEY")
TRACE_DB_PATH = os.getenv("TRACE_DB_PATH", "data/traces/mafin.sqlite3")
STRUCTURED_OUTPUT_MODE = os.getenv("STRUCTURED_OUTPUT_MODE", "manual").strip().lower()
STRUCTURED_OUTPUT_MAX_RETRIES = max(1, int(os.getenv("STRUCTURED_OUTPUT_MAX_RETRIES", "2")))
STRUCTURED_OUTPUT_RETRY_BASE_SECONDS = max(
    0.0,
    float(os.getenv("STRUCTURED_OUTPUT_RETRY_BASE_SECONDS", "8")),
)
STRUCTURED_OUTPUT_RETRY_MAX_SECONDS = max(
    STRUCTURED_OUTPUT_RETRY_BASE_SECONDS,
    float(os.getenv("STRUCTURED_OUTPUT_RETRY_MAX_SECONDS", "90")),
)
OLLAMA_TIMEOUT_SECONDS = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "240"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "2048"))
LLM_MAX_CONCURRENCY = max(1, int(os.getenv("LLM_MAX_CONCURRENCY", "1")))

_OLLAMA_REASONING_ENV = os.getenv("OLLAMA_REASONING", "false").strip().lower()
if _OLLAMA_REASONING_ENV in {"", "none", "null", "auto"}:
    OLLAMA_REASONING: bool | str | None = None
elif _OLLAMA_REASONING_ENV in {"1", "true", "yes", "on"}:
    OLLAMA_REASONING = True
elif _OLLAMA_REASONING_ENV in {"0", "false", "no", "off"}:
    OLLAMA_REASONING = False
else:
    OLLAMA_REASONING = _OLLAMA_REASONING_ENV


SPECIALIST_ROLES = ("technical", "sentiment", "fundamental", "macro", "risk")
DEBATE_ROLES = ("bull", "bear")
MODERATOR_ROLE = "moderator"
SINGLE_ROLE = "single_llm"


@dataclass(frozen=True)
class ModelRoute:
    """Roteamento de modelos por papel.

    `local` é usado para validação estrutural barata. `homogeneous` força um
    modelo único em todos os papéis. `heterogeneous` lê os modelos por papel do
    ambiente.
    """

    technical: str = DEFAULT_LLM
    sentiment: str = DEFAULT_LLM
    fundamental: str = DEFAULT_LLM
    macro: str = DEFAULT_LLM
    risk: str = DEFAULT_LLM
    bull: str = DEFAULT_LLM
    bear: str = DEFAULT_LLM
    moderator: str = DEFAULT_LLM
    preset: str = "custom"

    @classmethod
    def homogeneous(cls, model: str, *, preset: str) -> "ModelRoute":
        return cls(
            technical=model,
            sentiment=model,
            fundamental=model,
            macro=model,
            risk=model,
            bull=model,
            bear=model,
            moderator=model,
            preset=preset,
        )

    @classmethod
    def from_env(cls) -> "ModelRoute":
        return cls(
            technical=normalize_ollama_model(os.getenv("TECHNICAL_LLM", DEFAULT_LLM)),
            sentiment=normalize_ollama_model(os.getenv("SENTIMENT_LLM", DEFAULT_LLM)),
            fundamental=normalize_ollama_model(os.getenv("FUNDAMENTAL_LLM", DEFAULT_LLM)),
            macro=normalize_ollama_model(os.getenv("MACRO_LLM", DEFAULT_LLM)),
            risk=normalize_ollama_model(os.getenv("RISK_LLM", DEFAULT_LLM)),
            bull=normalize_ollama_model(os.getenv("BULL_LLM", DEFAULT_LLM)),
            bear=normalize_ollama_model(os.getenv("BEAR_LLM", DEFAULT_LLM)),
            moderator=normalize_ollama_model(os.getenv("MODERATOR_LLM", DEFAULT_LLM)),
            preset="heterogeneous",
        )

    def as_dict(self) -> dict[str, str]:
        return asdict(self)

    def unique_models(self) -> list[str]:
        models = [
            self.technical,
            self.sentiment,
            self.fundamental,
            self.macro,
            self.risk,
            self.bull,
            self.bear,
            self.moderator,
        ]
        return sorted(set(models))


def get_model_route(preset: str | None = None) -> ModelRoute:
    selected = (preset or MODEL_ROUTE_PRESET or "heterogeneous").strip().lower()
    if selected == "env":
        selected = (MODEL_ROUTE_PRESET or "heterogeneous").strip().lower()
        if selected == "env":
            selected = "heterogeneous"

    if selected in {"role", "roles", "b4r", "heterogeneous"}:
        return ModelRoute.from_env()
    if selected in {"b4h", "homogeneous"}:
        return ModelRoute.homogeneous(B4H_LLM, preset="homogeneous")
    if selected == "local":
        return ModelRoute.homogeneous(LOCAL_LLM, preset="local")
    raise ValueError(f"Unknown model route preset: {preset!r}")


DEFAULT_TEMPERATURE = 0.2
# B2 samples at a higher temperature than B1; see M01-D04 before calling it an ablation.
SELF_CONSISTENCY_TEMPERATURE = 0.4
ROUTES = get_model_route()


BaselineName = Literal["b1", "b2", "b3h", "b3r", "b4h", "b4r"]
RouteKind = Literal["single", "homogeneous", "heterogeneous", "none"]
Topology = Literal["single", "specialists", "rules"]
AblationFactor = Literal["debate", "route", "self_consistency"]


@dataclass(frozen=True)
class BaselineSpec:
    """Topologia e rota de um baseline, declaradas em vez de herdadas do ambiente.

    Topologia e rota são independentes de propósito: é a única forma de comparar
    duas variantes sabendo qual das duas dimensões mudou.
    """

    name: str
    topology: Topology
    route_kind: RouteKind
    enable_debate: bool = False
    self_consistency: bool = False
    self_refine: bool = False
    #: Declared intervention on the decomposition (M10): "" runs it as designed,
    #: "merged_roles" gives every check to one analyst, "isolated_evidence" keeps the
    #: roles but restricts each analyst's view to its own family's records.
    ablation: str = ""
    description: str = ""

    @property
    def roles(self) -> tuple[str, ...]:
        """Papéis efetivamente executados, na ordem de execução."""
        if self.topology == "rules":
            return ()
        if self.topology == "single":
            return (SINGLE_ROLE,)
        roles = [*SPECIALIST_ROLES]
        if self.enable_debate:
            roles.extend(DEBATE_ROLES)
        roles.append(MODERATOR_ROLE)
        return tuple(roles)


BASELINE_SPECS: dict[str, BaselineSpec] = {
    "r0": BaselineSpec(
        name="r0",
        topology="rules",
        route_kind="none",
        description="Controle determinístico por regras, sem LLM (M09).",
    ),
    "b1": BaselineSpec(
        name="b1",
        topology="single",
        route_kind="single",
        description="LLM única com prompt direto.",
    ),
    "b2": BaselineSpec(
        name="b2",
        topology="single",
        route_kind="single",
        self_consistency=True,
        description=(
            "LLM única com self-consistency. Em pacotes v2 é só a variação de número "
            "de amostras sobre b1 (mesmo prompt e temperatura), com agregação por "
            "restrição; o caminho v1 mantém raciocínio estruturado e temperatura "
            "própria e não é comparável com o v2."
        ),
    ),
    "x1": BaselineSpec(
        name="x1",
        topology="single",
        route_kind="single",
        self_refine=True,
        description=(
            "Self-Refine (Madaan et al., 2023) adaptado ao contrato v2: o mesmo modelo "
            "gera, critica a própria resposta e revisa (M09/L09)."
        ),
    ),
    "b3h": BaselineSpec(
        name="b3h",
        topology="specialists",
        route_kind="homogeneous",
        description="Especialistas e moderador, sem debate, modelo homogêneo.",
    ),
    "b3r": BaselineSpec(
        name="b3r",
        topology="specialists",
        route_kind="heterogeneous",
        description="Especialistas e moderador, sem debate, roteamento por papel.",
    ),
    "b3n": BaselineSpec(
        name="b3n",
        topology="specialists",
        route_kind="homogeneous",
        ablation="merged_roles",
        description=(
            "Ablação de papéis (M10): um único analista responde todos os checks e o "
            "moderador monta o registro; a informação é a mesma de b3h."
        ),
    ),
    "b3i": BaselineSpec(
        name="b3i",
        topology="specialists",
        route_kind="homogeneous",
        ablation="isolated_evidence",
        description=(
            "Ablação de informação (M10): os mesmos papéis de b3h, mas cada analista "
            "vê apenas os registros da sua família."
        ),
    ),
    "b3s": BaselineSpec(
        name="b3s",
        topology="specialists",
        route_kind="homogeneous",
        self_consistency=True,
        description=(
            "Controle de inferência extra (M10): amostras independentes por família, "
            "agregadas por restrição, sem interação; orçamento comparável ao de b4h."
        ),
    ),
    "b4h": BaselineSpec(
        name="b4h",
        topology="specialists",
        route_kind="homogeneous",
        enable_debate=True,
        description="Arquitetura completa com debate, modelo homogêneo.",
    ),
    "b4r": BaselineSpec(
        name="b4r",
        topology="specialists",
        route_kind="heterogeneous",
        enable_debate=True,
        description="Arquitetura completa com debate, roteamento por papel.",
    ),
}

BASELINE_NAMES: tuple[str, ...] = tuple(BASELINE_SPECS)

RETIRED_BASELINE_NAMES = {
    "b3": (
        "b3 resolvia a rota a partir do ambiente e executou heterogêneo enquanto "
        "b4h executou homogêneo, confundindo debate e roteamento. Escolha b3h ou b3r."
    ),
}


def get_baseline_spec(name: str) -> BaselineSpec:
    if name in RETIRED_BASELINE_NAMES:
        raise ValueError(f"Baseline {name!r} foi retirado: {RETIRED_BASELINE_NAMES[name]}")
    try:
        return BASELINE_SPECS[name]
    except KeyError:
        raise ValueError(
            f"Baseline desconhecido: {name!r}. Disponíveis: {', '.join(BASELINE_NAMES)}."
        ) from None


def get_baseline_route(name: str, *, single_model: str | None = None) -> ModelRoute:
    """Rota resolvida do baseline, sem consultar `MODEL_ROUTE_PRESET`."""
    spec = get_baseline_spec(name)
    if spec.topology == "rules":
        # Um controle sem chamada de modelo não tem rota; forjar uma afirmaria um
        # modelo que nunca foi chamado.
        return ModelRoute.homogeneous("none", preset="none")
    if spec.topology == "single":
        return ModelRoute.homogeneous(single_model or DEFAULT_LLM, preset="single")
    return get_model_route(spec.route_kind)


def resolve_baseline_route(name: str, *, single_model: str | None = None) -> dict[str, Any]:
    """Registro da configuração resolvida, incluindo o mapa papel -> modelo.

    Só entram os papéis que o baseline executa: registrar bull/bear em uma
    variante sem debate afirmaria um modelo que nunca foi chamado.
    """
    spec = get_baseline_spec(name)
    route = get_baseline_route(name, single_model=single_model)
    if spec.topology == "rules":
        roles = {}
    elif spec.topology == "single":
        roles = {SINGLE_ROLE: single_model or DEFAULT_LLM}
    else:
        role_models = route.as_dict()
        roles = {role: role_models[role] for role in spec.roles}
    return {
        "baseline": spec.name,
        "topology": spec.topology,
        "debate": spec.enable_debate,
        "self_consistency": spec.self_consistency,
        "route_kind": spec.route_kind,
        "route_preset": route.preset,
        "roles": roles,
    }


def compare_baseline_routes(first: dict[str, Any], second: dict[str, Any]) -> dict[str, Any]:
    """Diferenças entre duas configurações resolvidas, dimensão a dimensão."""
    first_roles: dict[str, str] = first["roles"]
    second_roles: dict[str, str] = second["roles"]
    shared = sorted(set(first_roles) & set(second_roles))
    return {
        "topology_differs": first["topology"] != second["topology"],
        "debate_differs": first["debate"] != second["debate"],
        "self_consistency_differs": first["self_consistency"] != second["self_consistency"],
        "route_kind_differs": first["route_kind"] != second["route_kind"],
        "roles_only_in_first": sorted(set(first_roles) - set(second_roles)),
        "roles_only_in_second": sorted(set(second_roles) - set(first_roles)),
        "shared_role_model_differences": {
            role: (first_roles[role], second_roles[role])
            for role in shared
            if first_roles[role] != second_roles[role]
        },
    }


def check_ablation_pair(
    first: str,
    second: str,
    factor: AblationFactor,
    *,
    single_model: str | None = None,
) -> list[str]:
    """Violações que impedem o par de ser uma ablação de `factor`.

    Lista vazia significa que exatamente uma dimensão muda entre os dois braços.
    """
    left = resolve_baseline_route(first, single_model=single_model)
    right = resolve_baseline_route(second, single_model=single_model)
    diff = compare_baseline_routes(left, right)
    violations: list[str] = []

    if diff["topology_differs"]:
        violations.append(
            f"topologia difere: {first}={left['topology']} vs {second}={right['topology']}"
        )

    if factor == "debate":
        if not diff["debate_differs"]:
            violations.append(f"debate não difere: ambos os braços usam debate={left['debate']}")
        if diff["route_kind_differs"]:
            violations.append(
                f"roteamento difere: {first}={left['route_kind']} vs {second}={right['route_kind']}"
            )
        if diff["shared_role_model_differences"]:
            violations.append(
                "papéis compartilhados com modelos diferentes: "
                f"{diff['shared_role_model_differences']}"
            )
        unexpected = [
            role
            for role in diff["roles_only_in_first"] + diff["roles_only_in_second"]
            if role not in DEBATE_ROLES
        ]
        if unexpected:
            violations.append(
                f"papéis não relacionados ao debate presentes em um só braço: {unexpected}"
            )
        if diff["self_consistency_differs"]:
            violations.append("self-consistency difere entre os braços")

    elif factor == "route":
        if not diff["route_kind_differs"]:
            violations.append(
                f"roteamento não difere: ambos os braços usam route_kind={left['route_kind']}"
            )
        if diff["debate_differs"]:
            violations.append(
                f"debate difere: {first}={left['debate']} vs {second}={right['debate']}"
            )
        if diff["roles_only_in_first"] or diff["roles_only_in_second"]:
            violations.append(
                "conjunto de papéis difere: "
                f"{diff['roles_only_in_first']} / {diff['roles_only_in_second']}"
            )
        if not diff["shared_role_model_differences"]:
            violations.append(
                "nenhum papel muda de modelo: os presets resolvem para os mesmos modelos"
            )

    elif factor == "self_consistency":
        if not diff["self_consistency_differs"]:
            violations.append("self-consistency não difere entre os braços")
        if diff["shared_role_model_differences"]:
            violations.append(
                "papéis compartilhados com modelos diferentes: "
                f"{diff['shared_role_model_differences']}"
            )
        if diff["debate_differs"] or diff["roles_only_in_first"] or diff["roles_only_in_second"]:
            violations.append("topologia efetiva difere entre os braços")

    else:
        raise ValueError(f"Fator de ablação desconhecido: {factor!r}")

    return violations


@dataclass(frozen=True)
class DebateConfig:
    max_rounds: int = int(os.getenv("DEBATE_MAX_ROUNDS", "3"))
    min_rounds: int = int(os.getenv("DEBATE_MIN_ROUNDS", "2"))
    convergence_threshold: float = float(os.getenv("DEBATE_CONVERGENCE_THRESHOLD", "0.88"))


DEBATE = DebateConfig()
