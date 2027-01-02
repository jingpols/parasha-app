#!/usr/bin/env python3
"""Build per-book cross-reference shards from the OpenBible TSV dataset.

Output format: data/xrefs/GEN.json, etc.
Each file maps USFM-style verse IDs to [target_id, votes] pairs.
Attribution: OpenBible.info cross-references dataset (CC BY).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

BOOK_CODES = """GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAH HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV""".split()
OSIS_BOOKS = """Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev""".split()
BOOK_MAP = {name.lower(): code for name, code in zip(OSIS_BOOKS, BOOK_CODES)}
BOOK_MAP.update({
    "ge": "GEN", "ex": "EXO", "exo": "EXO", "psa": "PSA", "psalm": "PSA", "psalms": "PSA",
    "songofsolomon": "SNG", "song": "SNG", "sos": "SNG", "cant": "SNG",
    "joel": "JOL", "ezk": "EZK", "zec": "ZEC", "john": "JHN", "jhn": "JHN",
    "phil": "PHP", "php": "PHP", "philemon": "PHM", "philem": "PHM",
    "1cor": "1CO", "2cor": "2CO", "1th": "1TH", "2th": "2TH",
    "1tim": "1TI", "2tim": "2TI", "1pet": "1PE", "2pet": "2PE",
    "1jn": "1JN", "2jn": "2JN", "3jn": "3JN",
})
for code in BOOK_CODES:
    BOOK_MAP[code.lower()] = code

VERSE_RE = re.compile(r"^([1-3]?[A-Za-z]+)\.(\d+)\.(\d+)$")


def normalize_ref(raw: str) -> str | None:
    # OpenBible can contain verse ranges. Keep the starting verse of the range.
    first = raw.strip().split("-", 1)[0]
    match = VERSE_RE.fullmatch(first)
    if not match:
        return None
    book = BOOK_MAP.get(match.group(1).lower())
    if not book:
        return None
    chapter, verse = int(match.group(2)), int(match.group(3))
    if chapter < 1 or verse < 1:
        return None
    return f"{book}.{chapter}.{verse}"


def build(input_file: Path, output_dir: Path, min_votes: int, max_per_verse: int) -> None:
    if not input_file.is_file():
        raise SystemExit(f"Input file not found: {input_file}")
    if min_votes < 0 or max_per_verse < 1:
        raise SystemExit("--min-votes must be >= 0 and --max-per-verse must be >= 1")

    edges: dict[str, dict[str, int]] = defaultdict(dict)
    accepted = skipped = 0
    with input_file.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t")
        for row in reader:
            if len(row) < 3 or row[0].strip().lower() == "from verse":
                continue
            source, target = normalize_ref(row[0]), normalize_ref(row[1])
            try:
                votes = int(row[2].strip())
            except ValueError:
                skipped += 1
                continue
            if not source or not target or source == target or votes < min_votes:
                skipped += 1
                continue
            edges[source][target] = max(votes, edges[source].get(target, votes))
            accepted += 1

    if not edges:
        raise SystemExit("No valid cross-references found; refusing to overwrite shards")

    shards: dict[str, dict[str, list[list[str | int]]]] = defaultdict(dict)
    for source, targets in edges.items():
        ranked = sorted(targets.items(), key=lambda item: (-item[1], item[0]))[:max_per_verse]
        shards[source.split(".", 1)[0]][source] = [[target, votes] for target, votes in ranked]

    output_dir.mkdir(parents=True, exist_ok=True)
    # Remove only previous book shards, not unrelated files.
    for code in BOOK_CODES:
        old = output_dir / f"{code}.json"
        if old.exists() and code not in shards:
            old.unlink()
    for book, data in sorted(shards.items()):
        target = output_dir / f"{book}.json"
        target.write_text(json.dumps(dict(sorted(data.items())), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    manifest = {
        "source": "OpenBible.info cross-references (CC BY)",
        "format": "USFM verse ID -> [target ID, votes]",
        "min_votes": min_votes,
        "max_per_verse": max_per_verse,
        "books": sorted(shards),
        "source_verses": len(edges),
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {len(shards)} book shards, {len(edges)} source verses, {accepted} accepted rows; {skipped} skipped")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate per-book cross-reference shards from OpenBible TSV")
    parser.add_argument("--input", type=Path, default=Path("cross_references.txt"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/xrefs"))
    parser.add_argument("--min-votes", type=int, default=2)
    parser.add_argument("--max-per-verse", type=int, default=25)
    args = parser.parse_args()
    build(args.input, args.out_dir, args.min_votes, args.max_per_verse)


if __name__ == "__main__":
    main()
