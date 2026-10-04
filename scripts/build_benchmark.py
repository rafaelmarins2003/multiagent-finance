"""Write or verify frozen synthetic equity-constraint benchmark releases.

`--verify` regenerates every file of each selected release and compares bytes with
the files on disk. Changing the generator, rules or v2 validation in a way that
alters a release must produce a new release version instead of silently rewriting
a frozen one; `--write` refuses to overwrite a differing release unless
`--allow-overwrite` is given.
"""

from __future__ import annotations

import argparse
import sys

from mafin.benchmark.release import RELEASES, verify_release, write_release


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true")
    action.add_argument("--verify", action="store_true")
    parser.add_argument(
        "--release",
        choices=sorted(RELEASES),
        action="append",
        default=None,
        help="Release to write or verify (repeatable). Default: every release.",
    )
    parser.add_argument("--allow-overwrite", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    failed = False
    for version in args.release or sorted(RELEASES):
        release = RELEASES[version]
        directory = release.directory
        existing = directory.is_dir() and any(directory.glob("*.json"))
        if args.verify or (existing and not args.allow_overwrite):
            problems = verify_release(directory, release)
            if problems:
                print(f"{version}: differs from regeneration: {', '.join(problems)}",
                      file=sys.stderr)
                failed = True
            else:
                print(f"Verified {directory}: every file matches a fresh regeneration.")
            continue
        files = write_release(release)
        print(f"Wrote {len(files)} files to {directory}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
