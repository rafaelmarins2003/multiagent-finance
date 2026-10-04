# Publish the research artifact through GitHub Releases

GitHub Releases can host the package on the project's existing public repository;
no website, domain or paid hosting is needed. Each asset must be smaller than
2 GiB, and GitHub documents no total release-size or bandwidth limit. The final
archive is about 357 MB. See the [official release documentation](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).

**Published October 4, 2026:** the [public release](https://github.com/rafaelmarins2003/multiagent-finance/releases/tag/main-0.2-artifact.3)
contains all three verified assets. Server-side checksums and anonymous downloads
match their local originals. M13 is complete. The following records the procedure
used; do not recreate or replace this published release.

Authenticate in your own terminal without sharing passwords or tokens:

```bash
gh auth login --hostname github.com --git-protocol ssh --web
```

From the repository root, verify the retained archive. The checksum lists its
basename, so run verification in `data/results/artifacts/`:

```bash
cd data/results/artifacts
sha256sum -c main-0.2-artifact.3.tar.gz.sha256
cd ../../..
```

Create a draft with the three prepared assets and reviewed release notes:

```bash
gh release create main-0.2-artifact.3 \
  data/results/artifacts/main-0.2-artifact.3.tar.gz \
  data/results/artifacts/main-0.2-artifact.3.tar.gz.sha256 \
  data/results/artifacts/main-0.2-artifact.3.reproduction.json \
  --repo rafaelmarins2003/multiagent-finance --target main --draft \
  --title "Main study offline research artifact (main-0.2-artifact.3)" \
  --notes-file docs/research/main-artifact-release-notes.md
```

The attached artifact is the authoritative frozen study. The release tag uses the
remote `main` branch; GitHub's automatic source archives may represent earlier
repository code. The release notes explicitly explain this distinction. This
workflow does not push the staged working tree or change repository visibility.

Inspect the draft's uploaded assets and server-side SHA-256 before publication:

```bash
gh api repos/rafaelmarins2003/multiagent-finance/releases/403151861 \
  --jq '.assets[] | {name, size, digest}'
```

The archive digest must be
`sha256:c833569aa0b2def7f733a10112c1c0541a6ca00bbffa3e4669f90b0eb56c9fe8`.
After all three assets are uploaded and checked, publish:

```bash
gh release edit main-0.2-artifact.3 --draft=false --latest=false \
  --repo rafaelmarins2003/multiagent-finance
```

The verified public URL is
`https://github.com/rafaelmarins2003/multiagent-finance/releases/tag/main-0.2-artifact.3`.
Anonymous downloads into a fresh directory have passed SHA-256 comparison; the
actual URL is now recorded in the manuscript and roadmap. Continue M14.
Independent reproduction remains a separate claim; public hosting alone does not
establish it.
