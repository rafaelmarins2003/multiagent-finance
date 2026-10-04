# mafin — Multi-Agent Portfolio Diagnosis

**Atualização de 2026-10-04:** M01–M13 concluídos no escopo de raciocínio sobre
restrições e evidências sintéticas. O [pacote público de reprodução](https://github.com/rafaelmarins2003/multiagent-finance/releases/tag/main-0.2-artifact.3)
contém o código congelado, entradas, referências, respostas e análise dos 5.016
itens planejados. A reprodução local gera o relatório e as tabelas idênticos aos
originais; os downloads públicos foram verificados por SHA-256. Use o arquivo
anexado à release para reproduzir o estudo. O [guia](docs/research/artifact-guide.md)
explica os comandos e limites. O [artigo atual](article/IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/README.md)
tem a [revisão técnica do M14 concluída](docs/research/manuscript-audit.md); faltam
confirmação de autoria, leitura final pelos autores e preparação de submissão.
O [roadmap](TODO.md) registra as pendências. O material
abaixo preserva o histórico do protótipo e das etapas de desenvolvimento.

Protótipo de pesquisa de diagnóstico de carteiras de ações brasileiras, com
especialistas em LangGraph e debate Bull/Bear opcional. O artigo submetido ao
ENIAC 2026 é um estudo exploratório: seus resultados não demonstram qualidade
financeira independente nem sensibilidade ao perfil do investidor.

Estado auditado em 2026-09-10: seis baselines estão implementados (B1, B2, B3-H,
B3-R, B4-H e B4-R), com tracing SQLite, manifestos e geração de artefatos.
Testes offline e planos sem inferência passaram. Integrações com Ollama,
`yfinance`, BCB e Brave Search existem; não foram revalidadas em serviços reais
nesta auditoria. Os snapshots enriquecidos, resultados individuais e traces
históricos não estão disponíveis neste checkout.

O [inventário de implementação e evidências](docs/research/evidence-inventory.md)
registra o que existe, o que foi verificado e o que permanece apenas relatado.
Os [defeitos abertos](docs/research/open-defects.md) orientam as próximas correções;
o [estado dos manuscritos](article/README.md) identifica os rascunhos históricos.

A definição proposta para o próximo estudo está em
[Contrato de diagnóstico](docs/research/diagnosis-contract.md), com
[12 casos sintéticos de exemplo](docs/research/diagnosis-cases.json). O documento
separa observações de risco, restrições do investidor e suficiência de evidência,
incluindo o escopo da alocação em ações. Essa proposta orientou o contrato v2,
implementado primeiro no B1 e, desde M09, em todos os braços do estudo.

M02 concluído em 2026-09-13: a [especificação da tarefa](docs/research/task-specification.md)
detalha o público, os limites e seis cenários adicionais; o
[plano de contribuição](docs/research/contribution-plan.md) define as perguntas,
os controles e as evidências exigidas. A [matriz de literatura](docs/research/literature-matrix.md)
registra fontes e comparações candidatas, e a
[avaliação de venues](docs/research/venue-assessment.md) delimita o escopo do artigo.
M03 tem um [guia de anotação](docs/research/annotation-guide.md) e um
[pacote de desenvolvimento com 28 casos sintéticos](docs/research/reference/README.md),
com entradas e referências separadas. A validação offline pode ser executada com
`uv run python scripts/validate_reference.py`. O validador também rederiva, a partir das entradas, o estado, as lacunas, os
limites e as fontes de suporte dos 54 checks, e falha em qualquer divergência.

M03 concluído em 2026-09-13 sem revisão financeira independente: não há revisores
disponíveis, anotações humanas nem concordância medida. A
[decisão de escopo](docs/research/scope-decision.md) restringe o estudo inicial a
raciocínio sintético sobre restrições e evidências. A decisão define a pergunta
principal com diagnósticos exatos em relação à referência e remove afirmações
sobre qualidade financeira das explicações ou benefício ao leitor.

M04 concluído em 2026-09-13: o [contrato v2 de diagnóstico](docs/research/diagnosis-v2.md)
(`src/mafin/diagnosis/`) define entrada com escopo, plano de checks e evidências
datadas, e saída com checks, lacunas, referências e resumo derivado em código. O v2
passa por workload, snapshot, estado do grafo, prompt, tracing, manifesto e
resultados. Desde o M09 todos os braços do estudo implementam o v2
([braços do estudo](docs/research/baseline-arms.md)); o grafo v1 de especialistas
continua recusando pacotes v2, e os resultados v1 continuam v1. Para montar um workload v2 com os
pacotes do M03:

```bash
uv run python scripts/build_diagnosis_workload.py --output data/workloads/m03_dev_v2.json
uv run python scripts/run_baselines.py --workload data/workloads/m03_dev_v2.json --baselines b1 --dry-run
```

M05 concluído em 2026-09-13: o [benchmark sintético 0.1](docs/research/benchmark-card.md)
tem 339 pacotes v2 de 85 carteiras e 2.551 checks com referência derivada por
regras. As partições de desenvolvimento, piloto e final são separadas por carteira
e por composição, com variantes pareadas de perfil, escopo e evidência. O release
fica em `data/public/equity-constraint-benchmark/0.1/` e é verificado por
regeneração; a partição final exige `--allow-final-split`.

```bash
uv run python scripts/build_benchmark.py --verify
uv run python scripts/run_baselines.py --workload data/public/equity-constraint-benchmark/0.1/workload-pilot.json --baselines b1 --limit-cases 2 --dry-run
```

A constituição do projeto, as prioridades e os critérios de conclusão das próximas
etapas de pesquisa estão em [TODO.md](TODO.md).

Decisões do responsável pelo projeto (2026-09-13), no [registro de decisões](docs/research/decision-log.md):
- o benchmark passa a ter notas de evidência em texto, em inglês, como condição de
  leitura;
- todos os braços recebem a convenção de citação;
- a execução usa a assinatura do Ollama Cloud, com paralelismo de até 3 e pausas nos
  limites, e os modelos serão revisados;
- o projeto é de código aberto: Apache-2.0 para o código e CC BY 4.0 para dados e
  documentação ([LICENSING.md](LICENSING.md)), com materiais de terceiros excluídos.

Release 0.2 do benchmark (2026-09-13), primeira etapa dessas decisões: mesmas regras,
partições e intervenções do 0.1, com semente nova, textos em inglês e uma nota de
evidência em inglês por registro (`mafin-evidence-notes/1`). Cada caso pode ser
apresentado como registros estruturados (`structured`) ou só como notas (`notes`);
os rótulos são os mesmos. O prompt do B1 passou para o inglês
(`mafin-diagnosis-prompt/en-4`) e traz as convenções da referência: citação, escolha
do motivo de lacuna e observações. O braço de análise
passa a ser `baseline@apresentação` (por exemplo `b1@notes`). Um extrator que
conhece os templates recupera 100% das notas, e isso deve ser informado junto a
qualquer resultado na condição `notes`. A triagem de modelos (OD-03) rodou só em
casos de desenvolvimento e escolheu `deepseek-v4.1-flash` com raciocínio como modelo
principal e `glm-5.3-flash` com raciocínio para robustez
([revisão de modelos](docs/research/model-review.md#results)); nenhum resultado de
avaliação foi produzido. O release 0.1 continua congelado.

```bash
uv run python scripts/build_benchmark.py --verify --release 0.2
uv run python scripts/run_baselines.py --workload data/public/equity-constraint-benchmark/0.2/workload-development.json \
  --baselines b1 --presentation notes --limit-cases 2 --dry-run
uv run python scripts/score_diagnoses.py CAMINHO/DOS/RESULTADOS --release 0.2 --split development
```

M11 concluído em 2026-09-22. O [piloto](docs/research/pilot-review.md) contabiliza
os 700 resultados originais e preserva as falhas. A segunda correção dos revisores
completou 112/112 resultados de validação sem falhas de caso; ainda houve tentativas
com erro recuperadas por retry. O [protocolo](docs/research/protocol.md) está
congelado de forma privada, com três repetições, B2 em k=1/2/3 e
[11 blocos / 5.016 resultados planejados](docs/research/main-execution-plan.json).
A projeção completa é de 15,45–18,77 horas de execução, sem contar resets do provedor
ou interrupções. Ainda não há análise da partição final nem validação de adequação
financeira.

O [preflight de M12](docs/research/m12-preflight.md) passou em 2026-09-26:
349 testes, Ruff e os 11 planos sem inferência foram verificados em uma cópia
limpa e isolada. A análise secundária está implementada. Corrigimos apenas o
registro de temperatura dos manifestos v2: as 423 tentativas originais de B2/B3s
já registravam 0,2 no cliente; os manifestos indicavam 0,4 incorretamente.
A supervisão e a auditoria de conclusão passaram por novo preflight: **365 testes**,
Ruff e os 11 planos. A [execução final de M12](docs/research/main-execution.md)
começou em **2026-09-26 às 14:34 de Brasília**, com três workers, pausas do provedor
e reexecuções vinculadas e limitadas. O estado operacional está em
`data/results/main-0.2/status.json`. A análise automática só lê a referência final
após a auditoria de todos os resultados planejados. M12 segue aberto, sem análise
intermediária de qualidade.

Os comandos abaixo inspecionam ou reproduzem o piloto; não iniciam M12.

```bash
PILOT_DRY_RUN=1 scripts/run_pilot.sh precision   # inspeciona o plano sem gastar nada
scripts/run_pilot.sh precision                   # e depois arms, repeats, robustness, structured
uv run python scripts/plan_main_experiment.py data/results/pilot-0.2/stage-precision \
  data/results/pilot-0.2/stage-repeats --split pilot --contrast b3h@notes b1@notes
```

M08 concluído em 2026-09-15: a pontuação mede o desfecho exato em relação à
referência em seis portões independentes (validade, estados, citações, lacunas,
observações e resumo), com o mesmo desfecho sem o portão de citação como análise de
sensibilidade, componentes por check com a matriz de confusão completa, transições
contrafactuais e diferenças pareadas com bootstrap por carteira. As definições estão
no [dicionário de métricas](docs/research/metric-dictionary.md) e no
[plano de análise](docs/research/analysis-plan.md). Na conclusão de M08, nenhum
experimento comparativo havia sido executado; o piloto posterior está registrado em M11.

M09 concluído em 2026-09-15: todos os braços rodam sob o contrato v2 — controle
determinístico por regras (sem chamada de modelo), agente único, self-consistency
corrigida para variar só o número de amostras, Self-Refine como método externo
publicado, e decomposição por família de restrição com e sem debate. As definições,
as adaptações do método externo e as regras de orçamento estão em
[braços do estudo](docs/research/baseline-arms.md).

M10 concluído em 2026-09-15: a [matriz de experimentos](docs/research/experiment-matrix.md)
declara dez hipóteses com fator variado, controles, orçamento, fatia de dados e a
comparação que decide cada uma, além do que fica adiado e por quê. As intervenções
são braços que variam um fator de cada vez: tirar os papéis mantendo a informação,
restringir a informação mantendo os papéis, e gastar a inferência extra do debate sem
interação (mesmo número de chamadas do `b4h`). O verificador do M06 passa a ser medido
como detector das respostas que o desfecho rejeita. Na conclusão de M10, nenhum
experimento comparativo havia sido executado; o piloto posterior está registrado em M11.

M06 concluído em 2026-09-13: a [camada determinística e o verificador](docs/research/deterministic-verification.md)
calculam exposições, limites e restrições a partir do pacote v2, sem ler os rótulos.
A implementação independente concorda com os 2.551 checks do benchmark. O B1
preserva a resposta original e salva os achados de verificação separadamente.
Os [58 testes autorais do verificador](docs/research/verifier/README.md) também
documentam três erros apenas textuais que ele não detecta: texto livre permanece
sem avaliação semântica. Verificar a estrutura não valida a qualidade financeira.

```bash
uv run python scripts/audit_verifier.py
```

M07 concluído em 2026-09-13: a [medição de execução](docs/research/execution-measurement.md)
separa repetições planejadas, reexecuções e tentativas; registra manifestos com
configuração por braço e snapshot do código; e trata sobrecarga do provedor como fim
do bloco. Tokens, custo e latência desconhecidos nunca viram zero. Além dos testes
offline, um bloco curto real (B1, 2 casos do piloto × 2 repetições) confirmou a
telemetria de tokens e tempo e o manifesto completo. Também mostrou que o modelo omite
o registro de escopo nas citações, um ponto a resolver no M08/M09.

```bash
uv run python scripts/run_baselines.py --workload data/public/equity-constraint-benchmark/0.1/workload-pilot.json \
  --baselines b1 --limit-cases 2 --repetitions 2 --ordering counterbalanced --dry-run
```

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

## Carteiras e workloads

O corpus em `examples/portfolios/portfolios.json` contém 43 carteiras atribuídas
a fontes públicas, com URLs e datas. Os perfis são inferidos pelos autores,
não respostas de investidores; 27 carteiras usam pesos iguais assumidos.
A proveniência salva identifica os 20 casos da comparação enriquecida, mas não
recupera seus dados externos nem justifica a seleção. Consulte o inventário
para distribuições, limites de proveniência e checksums.

Gera carteiras estratificadas (perfis conservador/moderado/agressivo) para
desenvolvimento, em um workload sintético distinto do corpus histórico:

```bash
uv run python scripts/generate_workload.py --output data/workload.json
```

O gerador permite repetir a construção dos inputs; não fornece referência
independente nem resultados do teste contrafactual por perfil. A entrada
`--workload` carrega carteira e perfil com dados externos vazios. Use `--snapshot`
para executar sobre evidência externa previamente congelada.

## Baselines experimentais

Seis baselines compartilham o mesmo schema de saída (`PortfolioDiagnosisOutput`).
Topologia e rota têm configurações separadas. Isso ajuda a montar comparações,
mas não garante, sozinho, uma ablação controlada:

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

`b3r` × `b4r` e `b3h` × `b4h` permitem estudar a adição do debate sob a mesma
rota, mas também mudam o orçamento de inferência. Comparar rotas homogêneas e
heterogêneas muda os modelos e seus preços; não demonstra seleção superior por
competência. B1 × B2 muda prompt, temperatura e número de amostras, portanto
não isola self-consistency. Controles de informação e orçamento ainda precisam
ser definidos em M09/M10.

```bash
uv run python scripts/run_baselines.py --snapshot data/snapshots/snap.json

# verifica as dimensões declaradas pelo helper; não valida igualdade de
# prompts, temperaturas, informação efetiva ou orçamento de inferência
uv run python scripts/run_baselines.py \
  --workload data/workload.json \
  --baselines b1 b2 b3h b3r b4h b4r \
  --check-ablation b3r b4r debate \
  --check-ablation b4h b4r route \
  --dry-run
```

Resultados saem em `data/results/baselines_<timestamp>.json` e cada execução
é registrada em `TRACE_DB_PATH`: **texto do prompt e do system prompt**, resposta
bruta, resposta parseada, latência, tempo de backoff, tokens quando disponíveis,
modelos, hash de input e rota resolvida por papel. Textos de prompt têm limite
de armazenamento e sinalização de truncamento. Essa implementação atual não
recupera o texto dos prompts históricos que só tiveram hashes registrados.

## Manifesto de execução

Uma execução de `run_baselines.py` grava um manifesto no trace e no JSON de
resultados. Ele registra campos importantes: commit e estado do working tree, rota por papel de
cada braço, configuração de debate, amostras de self-consistency, concorrência,
política de retentativa, `num_predict`, temperatura, host do provedor, hash do
arquivo de entrada, semente de seleção, índice de repetição e a janela de
execução. Há validação dos campos declarados obrigatórios, mas o registro ainda
não cobre toda a configuração efetiva: a temperatura de B2 difere do valor
geral, e a semente de seleção é apenas registrada, sem controlar a seleção.

```bash
# duas execuções entram na mesma tabela?
uv run python scripts/compare_runs.py data/results/a.json data/results/b.json
```

Sai com código 4 quando diverge um campo da lista de comparação implementada.
Uma saída sem divergências nessa lista não certifica comparabilidade: mudanças
na rota de modelos e em outros campos ainda não bloqueiam a agregação. A
proveniência histórica registra concorrências 1 e 3 na mesma análise, mas os
arquivos individuais necessários para repetir essa comparação estão ausentes.

## Reprodução das tabelas e figuras

O pipeline emite as tabelas e figuras declaradas para um experimento **quando
seus resultados e traces estão disponíveis**. Neste checkout, o comando legado
abaixo termina com código 1 por ausência dos arquivos de resultados. Os
manuscritos ainda têm tabelas escritas manualmente e figuras antigas; não
incorporam automaticamente os artefatos em `tables/legacy_enriched/` e
`figures/legacy_enriched/`.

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
- Falhas explícitas: dataset ausente/inválido (1), caso ausente em um braço (3),
  divergências nos campos de envelope verificados (4), métrica não declarada (5),
  chamada bem-sucedida sem contagem de tokens (6).
- `--sensitivity` recomputa o custo em cada cenário de tarifa e informa se a
  ordem entre os braços muda.

`legacy_enriched.toml` preserva uma exceção explícita para a concorrência
histórica mista; ela não torna as latências comparáveis. Os cálculos atuais
ainda têm limitações de falhas, repetições e latência descritas nos defeitos
abertos. Concordância com consenso foi retirada do pipeline atual, mas a
avaliação sintética independente e a avaliação humana cega continuam propostas.
O script `generate_article_analysis.py` é histórico, contém preços e consenso
embutidos e ainda pode sobrescrever artefatos; não o use para novos estudos.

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
