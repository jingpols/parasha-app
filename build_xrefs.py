import csv
import json
import re
from collections import defaultdict
from pathlib import Path

BOOK_MAP = {
    "Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers",
    "Deut": "Deuteronomy", "Josh": "Joshua", "Judg": "Judges", "Ruth": "Ruth",
    "1Sam": "1 Samuel", "2Sam": "2 Samuel", "1Kgs": "1 Kings", "2Kgs": "2 Kings",
    "1Chr": "1 Chronicles", "2Chr": "2 Chronicles", "Ezra": "Ezra", "Neh": "Nehemiah",
    "Esth": "Esther", "Job": "Job", "Ps": "Psalms", "Prov": "Proverbs",
    "Eccl": "Ecclesiastes", "Song": "Song of Solomon", "Isa": "Isaiah", "Jer": "Jeremiah",
    "Lam": "Lamentations", "Ezek": "Ezekiel", "Dan": "Daniel", "Hos": "Hosea",
    "Joel": "Joel", "Amos": "Amos", "Obad": "Obadiah", "Jonah": "Jonah",
    "Mic": "Micah", "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah",
    "Hag": "Haggai", "Zech": "Zechariah", "Mal": "Malachi",
    "Matt": "Matthew", "Mark": "Mark", "Luke": "Luke", "John": "John",
    "Acts": "Acts", "Rom": "Romans", "1Cor": "1 Corinthians", "2Cor": "2 Corinthians",
    "Gal": "Galatians", "Eph": "Ephesians", "Phil": "Philippians", "Col": "Colossians",
    "1Tess": "1 Thessalonians", "2Tess": "2 Thessalonians", "1Thess": "1 Thessalonians",
    "2Thess": "2 Thessalonians", "1Tim": "1 Timothy", "2Tim": "2 Timothy",
    "Titus": "Titus", "Phlm": "Philemon", "Heb": "Hebrews", "Jas": "James",
    "1Pet": "1 Peter", "2Pet": "2 Peter", "1John": "1 John", "2John": "2 John",
    "3John": "3 John", "Jude": "Jude", "Rev": "Revelation",
}

REF_RE = re.compile(r"^([1-3]?[A-Za-z]+)\.(\d+)\.(\d+)$")


def parse_ref(token: str) -> str | None:
    m = REF_RE.match(token.strip())
    if not m:
        return None
    book_code, chap, verse = m.groups()
    book = BOOK_MAP.get(book_code)
    if not book:
        return None
    return f"{book} {int(chap)}:{int(verse)}"


def build_xrefs(tsv_path: str, out_path: str, min_votes: int = 1, max_per_verse: int = 25) -> None:
    grouped: dict[str, list[tuple[int, str]]] = defaultdict(list)

    with open(tsv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        for row in reader:
            if len(row) < 2:
                continue
            src = parse_ref(row[0])
            if not src:
                continue
            target_raw = row[1].split("-")[0]  # keep start verse for single-verse lookups
            dst = parse_ref(target_raw)
            if not dst or dst == src:
                continue
            votes = 0
            if len(row) >= 3:
                try:
                    votes = int(row[2])
                except ValueError:
                    votes = 0
            if votes < min_votes:
                continue
            grouped[src].append((votes, dst))

    out: dict[str, list[str]] = {}
    for src, pairs in grouped.items():
        pairs.sort(key=lambda x: (-x[0], x[1]))
        seen = set()
        refs = []
        for _, dst in pairs:
            if dst not in seen:
                seen.add(dst)
                refs.append(dst)
                if len(refs) >= max_per_verse:
                    break
        if refs:
            out[src] = refs

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))

    print(f"Wrote {len(out):,} verse keys -> {out_path}")


if __name__ == "__main__":
    build_xrefs("cross_references.txt", "parasha-data/xrefs.json", min_votes=1, max_per_verse=25)
