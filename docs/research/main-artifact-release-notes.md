# Main synthetic equity-constraint study: offline artifact

This release contains the frozen source, synthetic benchmark inputs and reference
labels, retained model outputs and SQLite traces, audited execution records, and
offline analysis tools for the main study. Download `main-0.2-artifact.3.tar.gz`,
its `.sha256` file and the local reproduction receipt from the attached assets.

**Use the attached artifact for reproduction.** GitHub's automatic "Source code"
downloads reflect the repository tag, which may differ from the frozen inference
source. The exact study source is included inside the artifact and checked during
replay; its digest is
`10f16b33d6ab286dad94bb04f0130cff336a28b31a55bdc961b38b9a6ac28ef8`.

## Verify and reproduce

Archive size: 356,653,583 bytes. SHA-256:
`c833569aa0b2def7f733a10112c1c0541a6ca00bbffa3e4669f90b0eb56c9fe8`.

Use Python 3.13 and `uv`. Dependency setup may need network access; reanalysis
blocks network operations and needs no model account, API key or new inference.
Allow about 3 GB for extraction, plus dependencies and output.

```bash
sha256sum -c main-0.2-artifact.3.tar.gz.sha256
tar -xzf main-0.2-artifact.3.tar.gz
cd main-0.2-artifact.3
uv sync --project study --frozen --python 3.13
uv run --project study --no-sync python reproduce.py --artifact . --output reproduced
```

The embedded README explains provenance, new-inference procedures and limitations.
Replay regenerates the final report, descriptive diagnostics, four manuscript
assets and their provenance manifest, requiring exact equality with the archived
outputs. The September 30 local clean-extraction test passed under Python 3.13.15
with an empty process environment. It is an author-side reanalysis test;
independent replication and repeated hosted-model inference are not claimed.

## Findings and limits

All 5,016 planned items remain accounted for: 4,970 operational successes, six
execution failures and 40 unexecuted items. The primary B3h-minus-B1 effect is
+4.17 percentage points, 95% interval [-0.66, +9.43]; without the citation gate,
it is -0.66 points [-4.39, +3.73]. This does not establish general architecture
superiority or validate real-world financial suitability. The reference is
author-defined and independent of evaluated model answers. The artifact retains
all twelve prespecified secondary tests and documented scientific limitations.

The original SQLite seals covered main database files but omitted WAL companions.
This archive separately inventories all 31 WAL/shared-memory pairs, including
21 WALs with committed data. Original frozen results and seals retain their bytes.

Software is Apache-2.0. Project-owned synthetic-study data, documentation and
output records are CC BY 4.0 to the extent the owner holds rights; see the included
license texts. Credentials, real investor records, third-party broker portfolios,
provider weights and manuscript/templates are excluded. Historical workstation
paths are retained as metadata; replay uses explicit confined mappings.
