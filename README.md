# mafin — Multi-Agent Portfolio Diagnosis

Pesquisa para o artigo submetido ao ENIAC 2026. O sistema executa um pipeline
multiagente (LangGraph) que diagnostica carteiras da B3 alinhadas ao perfil do
investidor, com debate adversarial Bull/Bear opcional.

Estado atual: B4 (multiagente + debate) roda fim a fim. Os baselines B1, B2,
B3, B4-H e B4-R estão implementados, com tracing SQLite por execução, presets
de roteamento (`local`, `b4h`, `b4r`) e micro-benchmark de compatibilidade.
Provedores reais (`yfinance`, BCB, Brave Search) alimentam o pipeline de
snapshots congelados.

## Requisitos

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) para gestão do ambiente
- [Ollama](https://ollama.com/) local em `http://localhost:11434` **ou**
  Ollama Cloud (`https://ollama.com`) via `OLLAMA_API_KEY`
- Modelo padrão local: `granite4.1:8b`

## Setup

```bash
# 1. Instalar dependências
uv sync --group dev

# 2. (Local) Baixar o modelo default no Ollama
ollama pull granite4.1:8b

# 3. (Opcional) Variáveis em .env
cp .env.example .env  # se existir, ou criar manualmente
```

### Variáveis de ambiente

Todas opcionais. Convenções: `*_LLM` definem o modelo por papel; o sufixo
`:cloud` é removido automaticamente quando o host é `ollama.com`.

| Variável | Default | Uso |
|---|---|---|
| `DEFAULT_LLM` / `DEFAULT_MODEL` | `granite4.1:8b` | Modelo base para todos os papéis |
| `LOCAL_LLM` | `granite4.1:8b` | Modelo do preset `local` |
| `B4H_LLM` | `DEFAULT_LLM` | Modelo único usado pelo B4-H |
| `MODEL_ROUTE_PRESET` | `b4r` | Preset ativo: `local`, `b4h` ou `b4r` |
| `TECHNICAL_LLM`, `SENTIMENT_LLM`, `FUNDAMENTAL_LLM`, `MACRO_LLM`, `RISK_LLM`, `BULL_LLM`, `BEAR_LLM`, `MODERATOR_LLM` | `DEFAULT_LLM` | Rota heterogênea (B4-R) |
| `OLLAMA_API_KEY` | — | Quando definida, host muda para `https://ollama.com` |
| `OLLAMA_HOST` | `http://localhost:11434` | Override explícito do host |
| `DEBATE_MAX_ROUNDS` | `3` | Rodadas máximas Bull/Bear |
| `DEBATE_MIN_ROUNDS` | `2` | Rodadas mínimas antes de checar convergência |
| `DEBATE_CONVERGENCE_THRESHOLD` | `0.88` | Score lexical de parada |
| `TRACE_DB_PATH` | `data/traces/mafin.sqlite3` | SQLite onde runs/calls/resultados ficam |
| `BRAVE_SEARCH_API_KEY` | — | Necessária para coleta de notícias |

## Smoke test

Roda o grafo completo (especialistas → debate → moderador) com dados mockados
ou com um snapshot real congelado:

```bash
uv run python scripts/smoke.py
uv run python scripts/generate_snapshot.py --output data/snapshots/snap.json
uv run python scripts/smoke.py --snapshot data/snapshots/snap.json
```

## Testes automatizados

```bash
uv run pytest
```

A suite em `tests/` cobre schemas (`Portfolio`, `UserProfile`), compilação do
grafo, agregação de self-consistency, persistência no tracing SQLite e o
loader de workload. Não chama o Ollama. O `scripts/smoke.py` permanece como
teste de integração manual.

## Workload sintético

Gera carteiras estratificadas (perfis conservador/moderado/agressivo) para
avaliação reprodutível:

```bash
uv run python scripts/generate_workload.py --output data/workload.json
```

## Baselines experimentais

Seis baselines compartilham o mesmo schema de saída (`PortfolioDiagnosisOutput`).
Topologia e rota são dimensões **independentes**, para que uma comparação entre
dois braços varie uma coisa só:

| Baseline | Topologia | Debate | Rota |
|---|---|---|---|
| B1 | LLM única, prompt direto | — | modelo único |
| B2 | LLM única + self-consistency (`n=5`) | — | modelo único |
| B3-H (`b3h`) | especialistas + moderador | não | homogênea (`B4H_LLM`) |
| B3-R (`b3r`) | especialistas + moderador | não | heterogênea (`*_LLM` por papel) |
| B4-H (`b4h`) | especialistas + debate + moderador | sim | homogênea |
| B4-R (`b4r`) | especialistas + debate + moderador | sim | heterogênea |

`b3` foi retirado: ele resolvia a rota a partir do ambiente e executou
heterogêneo enquanto `b4h` executou homogêneo, de modo que a comparação
publicada entre os dois variava debate **e** roteamento ao mesmo tempo.

Pares de ablação limpos: `b3r` × `b4r` e `b3h` × `b4h` isolam o debate;
`b4h` × `b4r` e `b3h` × `b3r` isolam o roteamento; `b1` × `b2` isola
self-consistency.

```bash
uv run python scripts/run_baselines.py --snapshot data/snapshots/snap.json

# imprime o mapa papel -> modelo de cada braço e aborta se o par declarado
# como ablação diferir em mais de uma dimensão
uv run python scripts/run_baselines.py \
  --workload data/workload.json \
  --baselines b1 b2 b3h b3r b4h b4r \
  --check-ablation b3r b4r debate \
  --check-ablation b4h b4r route \
  --dry-run
```

Resultados saem em `data/results/baselines_<timestamp>.json` e cada execução
é registrada em `TRACE_DB_PATH`: **texto do prompt e do system prompt**, resposta
bruta, resposta parseada, latência, tempo de backoff, tokens, modelos, hash de
input e rota resolvida por papel.

## Manifesto de execução

Toda invocação grava um manifesto — no trace e no JSON de resultados — com tudo
que pode mudar um número: commit e estado do working tree, rota por papel de
cada braço, configuração de debate, amostras de self-consistency, concorrência,
política de retentativa, `num_predict`, temperatura, host do provedor, hash do
arquivo de entrada, semente de seleção, índice de repetição e a janela de
execução. Campo obrigatório ausente é erro, não string vazia.

```bash
# duas execuções entram na mesma tabela?
uv run python scripts/compare_runs.py data/results/a.json data/results/b.json
```

Sai com código 4 quando um campo que muda a medição diverge. Nas execuções do
artigo submetido isso dispara de imediato: metade dos casos rodou com
`LLM_MAX_CONCURRENCY=3` e metade com `1`, e as duas metades foram agregadas na
mesma tabela de latência.

## Reprodução das tabelas e figuras

Um comando regenera todos os artefatos do artigo a partir dos traces
versionados. Nenhum número do manuscrito é digitado à mão.

```bash
uv run python scripts/reproduce_paper.py \
  --experiment config/experiments/legacy_enriched.toml \
  --sensitivity
```

- `config/tariffs.toml` guarda as tarifas por token com fonte e data de acesso;
  preço não pode ser embutido em código. Um modelo presente nos traces sem
  tarifa declarada **aborta** o cálculo (saída 2) em vez de sumir da conta.
- `config/experiments/*.toml` declara quais resultados e traces compõem cada
  experimento, em vez de uma lista de globs dentro do script.
- Falhas explícitas: caso ausente em um braço (3), execuções com envelopes
  incompatíveis agregadas na mesma métrica (4), métrica não declarada (5),
  chamada bem-sucedida sem contagem de tokens (6).
- `--sensitivity` recomputa o custo em cada cenário de tarifa e informa se a
  ordem entre os braços muda.

## Micro-benchmark de modelos

Valida compatibilidade de saída estruturada Pydantic, latência e parsing
antes de fixar a rota oficial:

```bash
uv run python scripts/benchmark_models.py --route-preset b4r --output data/benchmarks/b4r.json
```

## Layout

```
src/mafin/
  agents/        # Technical, Sentiment, Fundamental, Macro, Risk, Bull, Bear, Moderator
  analysis/      # Tarifas, carga de experimentos, métricas e emissão de tabelas/figuras
  baselines/     # B1/B2 (LLM única) + runner unificado para B1–B4R
  data/          # Portfolio, snapshot, workload, providers (yfinance, BCB, Brave)
  debate/        # Convergência lexical e orquestração de rodadas
  graph/         # Build do LangGraph, GraphState, instrumentação de métricas
  llm/           # Wrapper ChatOllama (local ou Ollama Cloud)
  tracing/       # SQLiteTraceStore + TraceContext por execução
config/          # tariffs.toml e definições de experimento (versionados)
scripts/         # smoke, generate_snapshot, generate_workload, run_baselines,
                 # benchmark_models, reproduce_paper
tests/           # Suite unitária (pytest, offline)
```
