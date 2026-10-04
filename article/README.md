# Manuscript status

Updated: 2026-09-27. The new authoritative English manuscript is
[`IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/main.tex`](IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/main.tex).
Its [README](IEEE_International_Conference_on_Industrial_Technology_2027___RAFAEL__MARINS/README.md)
records build instructions, venue requirements, evidence links, and remaining work.
M12's audited results, generated tables and qualified conclusions are incorporated;
the new working PDF compiles to six pages. The M13 artifact release, author
confirmation and final M14 claim review remain pending. The historical manuscripts
below are preserved.

## Historical ENIAC manuscripts

Updated: 2026-09-10, M01.

Both manuscript trees are historical drafts of the exploratory ENIAC study.
Their abstracts, tables and conclusions are not validated findings of the proposed
new study. A visible [shared status note](legacy-status-note.tex) is included in
both documents. M14 owns the full rewrite after the required experiments.

| Artifact | Role and limitation |
|---|---|
| [my_template/main.tex](my_template/main.tex) and its seven sections | Historical primary tree, with its Makefile and saved generated analysis artifacts. Numeric tables are still embedded manually in the results section. It is not the current ICIT manuscript. |
| [Template_SBC/template-latex/sbc-template.tex](Template_SBC/template-latex/sbc-template.tex) and its seven sections | A distinct legacy variant, with different section text and front matter. It is not synchronized with the primary tree. The available files do not establish which exact PDF was submitted. |
| [Old comparison aggregates](../data/results/article_comparison_metrics.json) and `my_template/figures/{cost_proxy,accuracy_proxy}.pdf` | Saved historical summaries, including circular consensus and historical pricing assumptions. Preserved for inspection, not an independent quality reference. |
| [Generated tables and provenance](my_template/tables/legacy_enriched/) and [generated figures](my_template/figures/legacy_enriched/) | A later saved analysis generation. These files are not included by either manuscript. Some values differ from the embedded tables; the missing raw inputs prevent adjudicating those differences. |
| [Legacy experiment definition](../config/experiments/legacy_enriched.toml) | Preserves the five old arms, input patterns and declared exceptions. Its input files are unavailable here. Running it currently fails with dataset error / exit 1. |

The [evidence inventory](../docs/research/evidence-inventory.md) distinguishes the
43 available static portfolios from the missing enriched snapshots, individual
results and traces. It also records model, concurrency, rerun and numerical
limitations. The [defect register](../docs/research/open-defects.md) assigns the
remaining methodological and editorial work.

No independent domain annotation, measured profile sensitivity, repeated-run
uncertainty estimate or controlled external-method comparison is present. JSON
validation and repository tests do not supply those missing evaluations. The
historical statement that human evaluation already replaced consensus in saved
`provenance.json` is incorrect; that file remains unchanged as evidence of the
earlier reporting state. Current generator wording has been corrected.

M01 preserves numeric tables, figures, aggregates and saved provenance. Original
manuscript source is recoverable at Git commit
`be03b3a152ce6095bed1b3d0b2c27f9bd3c36ebd`; byte checksums and paths are in the
[artifact manifest](../docs/research/artifact-manifest.json). The added status
notes and qualified opening of each results section are documentation changes,
not a recalculation or validation of the historical results.

For future experiments, use a new experiment name and separate output directories.
Do not overwrite these historical artifacts. `scripts/generate_article_analysis.py`
is still executable and contains legacy input patterns, embedded prices and
consensus metrics; it is retained for inspection, not as the new analysis path.
The current `reproduce_paper.py` produces declared outputs from supplied inputs;
it does not regenerate every number in these manuscripts.

M01 build check: the primary manuscript compiles in one LuaLaTeX pass, with output
kept under `/tmp/mafin-m01/latex-primary/`. Bibliography resolution and the full
publication build were not established by that check. The secondary draft fails
at its existing `Template_SBC/template-latex/sections/Metodologia.pdf` reference;
the missing figure and path need resolution in M14. See M01-D12.
