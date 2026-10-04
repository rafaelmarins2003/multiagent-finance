# Licensing

Copyright 2026 Rafael Marins Florenzano and contributors.

This project is open source under two licenses, chosen by the project owner on
2026-09-13 (decision OD-04 in the [decision log](docs/research/decision-log.md)).

| Material | License | Text |
|---|---|---|
| Software: `src/`, `scripts/`, `tests/`, `config/`, `pyproject.toml`, `uv.lock` | Apache License 2.0 (`Apache-2.0`) | [LICENSE](LICENSE) |
| Synthetic benchmark releases in `data/public/`, research documentation in `docs/`, `TODO.md`, `README.md`, `AGENTS.md` and generated aggregates `data/results/article_comparison_metrics.*` | Creative Commons Attribution 4.0 International (`CC-BY-4.0`) | [LICENSE-DATA](LICENSE-DATA) |
| Project-created synthetic cases, reference labels, recorded model responses to those cases, analysis reports and derived tables in a named standalone research-artifact release | Creative Commons Attribution 4.0 International (`CC-BY-4.0`), to the extent the project owner holds rights in that material | [LICENSE-DATA](LICENSE-DATA) |

Suggested attribution for the benchmark and documentation: “Synthetic
equity-constraint benchmark, by Rafael Marins Florenzano and contributors,
CC BY 4.0”, with the release version and repository URL.

## Not covered by these licenses

The following material is excluded until its redistribution rights are checked. It
keeps whatever terms its original owners set.

- `examples/portfolios/` and `examples/sample_portfolio.json`: portfolio compositions
  taken or adapted from third-party broker publications and news articles.
- `article/`: manuscript drafts together with third-party LaTeX templates and style
  files (for example the SBC template). The owner will choose terms for the
  manuscript text separately.
- Third-party dependencies installed by `uv` keep their own licenses.

No credentials, private investor data or live provider outputs are included in the
Git repository. Local results and traces under `data/results/` and `data/traces/`
remain gitignored. A named standalone research artifact may distribute the scoped
synthetic-study records described above, with an inventory and its own omissions.
Historical development traces outside that artifact are not included by this
license statement. The license does not cover model weights, third-party portfolios,
templates, dependencies or third-party works that might appear in outputs.
