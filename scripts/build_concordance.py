import json
import os
import re
import urllib.request
from collections import defaultdict

# Public-domain KJV Bible JSON (book -> chapters -> verses)
KJV_URL = "https://raw.githubusercontent.com/thiagobodruk/bible/master/json/en_kjv.json"
OUT_CONC_DIR = "data/concordance"
OUT_CHAINS_FILE = "data/chains.json"

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "had", "has", "have", "he", "her", "him", "his", "i", "in", "is", "it",
    "its", "me", "my", "no", "not", "of", "on", "or", "our", "out", "shall",
    "she", "so", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "thou", "thy", "to", "unto", "up", "us", "was", "we",
    "were", "what", "when", "which", "who", "will", "with", "ye", "you", "your"
}

BOOK_NAMES = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua", "Judges", "Ruth",
    "1 Samuel", "2 Samuel", "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles", "Ezra",
    "Nehemiah", "Esther", "Job", "Psalms", "Proverbs", "Ecclesiastes", "Song of Solomon",
    "Isaiah", "Jeremiah", "Lamentations", "Ezekiel", "Daniel", "Hosea", "Joel", "Amos",
    "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah",
    "Malachi", "Matthew", "Mark", "Luke", "John", "Acts", "Romans", "1 Corinthians",
    "2 Corinthians", "Galatians", "Ephesians", "Philippians", "Colossians",
    "1 Thessalonians", "2 Thessalonians", "1 Timothy", "2 Timothy", "Titus", "Philemon",
    "Hebrews", "James", "1 Peter", "2 Peter", "1 John", "2 John", "3 John", "Jude", "Revelation"
]

def build_concordance():
    print(f"Downloading KJV from {KJV_URL}...")
    req = urllib.request.Request(KJV_URL, headers={"User-Agent": "ParashaAppBuilder/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8-sig")
    books = json.loads(raw)

    # shard -> word -> [ "Book Ch:V", ... ]
    shards = defaultdict(lambda: defaultdict(list))
    word_re = re.compile(r"[a-z]+")

    for b_idx, book in enumerate(books):
        book_name = BOOK_NAMES[b_idx] if b_idx < len(BOOK_NAMES) else book.get("name", f"Book {b_idx+1}")
        for c_idx, verses in enumerate(book.get("chapters", [])):
            ch_num = c_idx + 1
            for v_idx, text in enumerate(verses):
                v_num = v_idx + 1
                ref = f"{book_name} {ch_num}:{v_num}"
                # Strip inline formatting tags if present
                clean_text = re.sub(r"\{[^}]*\}", "", text).lower()
                unique_words = set(word_re.findall(clean_text))
                for w in unique_words:
                    if len(w) < 3 or w in STOP_WORDS:
                        continue
                    first_letter = w[0]
                    shards[first_letter][w].append(ref)

    os.makedirs(OUT_CONC_DIR, exist_ok=True)
    for letter, words_map in sorted(shards.items()):
        out_path = os.path.join(OUT_CONC_DIR, f"{letter}.json")
        # Sort keys alphabetically for predictable diffs
        sorted_map = {k: words_map[k] for k in sorted(words_map.keys())}
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(sorted_map, f, separators=(",", ":"))
        print(f"Wrote {out_path} ({len(sorted_map)} words)")

def build_starter_chains():
    if os.path.exists(OUT_CHAINS_FILE):
        print(f"{OUT_CHAINS_FILE} already exists, skipping overwrite.")
        return

    os.makedirs(os.path.dirname(OUT_CHAINS_FILE), exist_ok=True)
    starter = {
        "covenant": {
            "title": "Covenant",
            "verses": [
                "Genesis 6:18",
                "Genesis 9:9",
                "Genesis 15:18",
                "Exodus 19:5",
                "Jeremiah 31:31",
                "Hebrews 8:6"
            ]
        },
        "passover": {
            "title": "Passover / Lamb",
            "verses": [
                "Exodus 12:3",
                "Exodus 12:13",
                "Isaiah 53:7",
                "John 1:29",
                "1 Corinthians 5:7"
            ]
        },
        "sabbath": {
            "title": "Sabbath",
            "verses": [
                "Genesis 2:3",
                "Exodus 20:8",
                "Isaiah 58:13",
                "Mark 2:27",
                "Hebrews 4:9"
            ]
        }
    }
    with open(OUT_CHAINS_FILE, "w", encoding="utf-8") as f:
        json.dump(starter, f, indent=2)
    print(f"Created starter {OUT_CHAINS_FILE}")

if __name__ == "__main__":
    build_concordance()
    build_starter_chains()
