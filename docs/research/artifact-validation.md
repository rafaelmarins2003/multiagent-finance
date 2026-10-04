# M13 local artifact validation — September 30, 2026

`main-0.2-artifact.3.tar.gz` is a local release candidate, not yet a public or
independently reproduced artifact. It is 356,653,583 bytes, with SHA-256
`c833569aa0b2def7f733a10112c1c0541a6ca00bbffa3e4669f90b0eb56c9fe8`.
The adjacent `.sha256` file passed `sha256sum -c`. Its `artifact.json` SHA-256 is
`1f119c8712b7f19fb12e0603b45e531b73ed6dd89bb5cd6a783732fccde3ba9b`.
The inventory contains 439 files and 114 explicit historical-path mappings.

The archive was extracted under `/tmp`, outside the project checkout. A new Python
3.13.15 environment was installed from the frozen `uv.lock`; the dependency cache
was populated during a previous clean extraction, not from the development
environment. No `.env` was present. The final full replay ran with an empty process
environment apart from `PATH`, `PYTHONNOUSERSITE` and `PYTHON_DOTENV_DISABLED`.
Its audit checked all schedules, parent chains, 93 originally sealed data files,
SQLite attempts and 31 additional WAL/shared-memory pairs. It recomputed all
5,016 planned items, the primary analysis and twelve secondary tests. The original
report, descriptive diagnostics, four generated paper assets and their provenance
manifest matched byte for byte. The ignored local receipt is
`data/results/artifacts/main-0.2-artifact.3.reproduction.json`.

The original execution seals hashed each main SQLite database but not its WAL.
Twenty-one WAL files contain committed data; the first candidate failed when those
files were absent. This candidate separately hashes every WAL/shared-memory pair
and checks the copied databases' committed-result counts. No original raw result,
frozen source file, reference label or scoring rule was changed. The reanalysis
blocks network calls and starts no inference. The test host still had the original
repository mounted; explicit path mapping and fail-closed unit tests rule out
fallback to its recorded absolute paths, but an independently isolated host test
has not been performed. An attempted nested mount namespace was denied by this
execution sandbox. No claim of independent reproduction follows from this test.

Before marking M13 complete, publish this exact archive and checksum at a stable
URL, then record the link in the manuscript. A third-party replay would strengthen
the reproducibility evidence, but is not represented as already done.
