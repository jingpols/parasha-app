#!/usr/bin/env python3
"""Convert OpenBible cross-references TSV into per-book JSON shards and manifest.json."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

BOOK_MAP = {
    "GEN": "GEN",
    "EXOD": "EXO",
    "LEV": "LEV",
    "NUM": "NUM",
    "DEUT": "DEU",
    "JOSH": "JOS",
    "JUDG": "JDG",
    "RUTH": "RUT",
    "1SAM": "1SA",
    "2SAM": "2SA",
    "1KGS": "1KI",
    "2KGS": "2KI",
    "1CHR": "1CH",
    "2CHR": "2CH",
    "EZRA": "EZR",
    "NEH": "NEH",
    "ESTH": "EST",
    "JOB": "JOB",
    "PS": "PSA",
    "PROV": "PRO",
    "ECCL": "ECC",
    "SONG": "SNG",
    "ISA": "ISA",
    "JER": "JER",
    "LAM": "LAM",
    "EZEK": "EZK",
    "DAN": "DAN",
    "HOS": "HOS",
    "JOEL": "JOL",
    "AMOS": "AMO",
    "OBAD": "OBA",
    "JONAH": "JON",
    "MIC": "MIC",
    "NAHUM": "NAH",
    "HAB": "HAB",
    "ZEPH": "ZEP",
    "HAG": "HAG",
    "ZECH": "ZEC",
    "MAL": "MAL",
    "MATT": "MAT",
    "MARK": "MRK",
    "LUKE": "LUK",
    "JOHN": "JHN",
    "ACTS": "ACT",
    "ROM": "ROM",
    "1COR": "1CO",
    "2COR": "2CO",
    "GAL": "GAL",
    "EPH": "EPH",
    "PHIL": "PHP",
    "COL": "COL",
    "1THESS": "1TH",
    "2THESS": "2TH",
    "1TIM": "1TI",
    "2TIM": "2TI",
    "TITUS": "TIT",
    "PHLM": "PHM",
    "HEB": "HEB",
    "JAS": "JAS",
    "1PET": "1PE",
    "2PET": "2PE",
    "1JOHN": "1JN",
    "2JOHN": "2JN",
    "3JOHN": "3JN",
    "JUDE": "JUD",
    "REV": "REV",
}


def normalize_ref(raw: str) -> str:
    """Normalize 'Gen.1.1' or '1Cor.13.13' into 'GEN.1.1' / '1CO.13.13'."""
    parts = raw.strip().split(".")
    if len(parts) < 3:
        return raw.strip().upper()
    book = BOOK_MAP.get(parts[0].upper(), parts[0].upper())
    return ".".join([book, *parts[1:]])


def sha256_short(payload: bytes, length: int = 8) -> str:
    return hashlib.sha256(payload).hexdigest()[:length]


def build_shards(
    tsv_path: Path,
    out_dir: Path,
    min_votes: int = 2,
    max_per_verse: int = 25,
) -> dict[str, object]:
    grouped_by_book: dict[str, dict[str, list[tuple[str, int]]]] = defaultdict(
        lambda: defaultdict(list)
    )

    with tsv_path.open("r", encoding="utf-8", newline="") as handle:
        lines = (line for line in handle if line.strip() and not line.startswith("#"))
        reader = csv.DictReader(lines, delimiter="\t")

        for row in reader:
            src_raw = (row.get("From Verse") or "").strip()
            dst_raw = (row.get("To Verse") or "").strip()
            votes_raw = (row.get("Votes") or "0").strip()

            if not src_raw or not dst_raw:
                continue

            # OpenBible occasionally encodes ranges like "Prov.1.1-Prov.1.7"
            dst_start = dst_raw.split("-", 1)[0]
            try:
                votes = int(votes_raw)
            except ValueError:
                votes = 0

            if votes < min_votes:
                continue

            src = normalize_ref(src_raw)
            dst = normalize_ref(dst_start)
            book_code = src.split(".", 1)[0]
            grouped_by_book[book_code][src].append((dst, votes))

    out_dir.mkdir(parents=True, exist_ok=True)
    books_meta: dict[str, dict[str, object]] = {}
    combined_hasher = hashlib.sha256()

    for book_code in sorted(grouped_by_book):
        verses_dict = grouped_by_book[book_code]
        shard_data: dict[str, list[list[object]]] = {}

        for src in sorted(verses_dict):
            ranked = sorted(verses_dict[src], key=lambda item: (-item[1], item[0]))[
                :max_per_verse
            ]
            # Compact tuple format serialized as JSON array: [targetRef, votes]
            shard_data[src] = [[dst, votes] for dst, votes in ranked]

        payload = json.dumps(
            shard_data, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")

        shard_file = f"{book_code}.json"
        (out_dir / shard_file).write_bytes(payload)

        book_hash = sha256_short(payload)
        combined_hasher.update(payload)

        books_meta[book_code] = {
            "file": shard_file,
            "verses": len(shard_data),
            "hash": book_hash,
        }

    build_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    manifest: dict[str, object] = {
        "version": f"{build_date}-{combined_hasher.hexdigest()[:6]}",
        "minVotes": min_votes,
        "maxPerVerse": max_per_verse,
        "books": books_meta,
    }

    manifest_path = out_dir / "manifest.json"
    manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")
    manifest_path.write_bytes(manifest_bytes)

    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build per-book xrefs JSON shards and manifest.json from OpenBible TSV."
    )
    parser.add_argument(
        "--input", required=True, type=Path, help="Path to OpenBible TSV file"
    )
    parser.add_argument(
        "--out-dir",
        default=Path("data/xrefs"),
        type=Path,
        help="Output directory for shards and manifest.json",
    )
    parser.add_argument("--min-votes", type=int, default=2)
    parser.add_argument("--max-per-verse", type=int, default=25)
    args = parser.parse_args()

    manifest = build_shards(args.input, args.out_dir, args.min_votes, args.max_per_verse)
    print(
        f"Built {len(manifest['books'])} book shards in {args.out_dir} "
        f"(version {manifest['version']})"
    )


if __name__ == "__main__":
    main()
