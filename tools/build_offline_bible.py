#!/usr/bin/env python3
"""Build bible_asv.json, the bundled offline Bible for bible_clock.py.

Fetches the American Standard Version (public domain) chapter by
chapter from the same wldeh/bible-api data the clock reads online
(via the jsDelivr CDN), and writes one JSON file:

    {book: {chapter: {verse: text}}}     book = API form, e.g. "1samuel"

Every chapter's verse count is checked against bible_structure.py;
the file is written only if everything matches, so the bundled copy
is never silently partial.

Run from anywhere:  python3 tools/build_offline_bible.py
Re-run it to refresh the bundled copy.
"""
import json
import os
import sys
import time

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from bible_structure import bible_structure  # noqa: E402

VERSION_CODE = "en-asv"
BASE = ("https://cdn.jsdelivr.net/gh/wldeh/bible-api/bibles/"
        + VERSION_CODE + "/books/{book}/chapters/{chapter}.json")
OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "bible_asv.json")


CACHE_DIR = "/tmp/bible_build_cache"  # resume support: reruns skip done chapters


def fetch_chapter(session, book, chapter):
    """All verses of one chapter as {verse_number: text}.

    Paced politely: jsDelivr answers a fast burst of requests with
    403s, so requests are spaced out, a 403/429 gets a long backoff,
    and finished chapters are cached in /tmp so a rerun resumes
    instead of starting over.
    """
    cache_path = os.path.join(CACHE_DIR, f"{book}_{chapter}.json")
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as f:
            return json.load(f)
    url = BASE.format(book=book, chapter=chapter)
    last_err = None
    for attempt in range(8):
        try:
            r = session.get(url, timeout=20)
            if r.status_code in (403, 429):
                print(f"  rate limited on {book} {chapter}, backing off 60 s",
                      flush=True)
                time.sleep(60)
                continue
            r.raise_for_status()
            verses = {row["verse"]: row["text"] for row in r.json()["data"]}
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(verses, f, ensure_ascii=False)
            time.sleep(0.25)
            return verses
        except Exception as e:  # retry CDN hiccups, then give up loudly
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"failed {url}: {last_err}")


def main():
    bible = {}
    failures = []
    total_chapters = 0
    total_verses = 0
    with requests.Session() as session:
        for book_data in bible_structure:
            name = book_data["book"]
            api_name = name.lower().replace(" ", "")
            # Keep in sync with bible_clock.api_book_name: the API
            # files the book "Psalm" under the plural "psalms".
            api_name = {"psalm": "psalms"}.get(api_name, api_name)
            chapters = {}
            for ch in book_data["chapters"]:
                chapter_no = ch["chapter"]
                expected = int(ch["verses"])
                verses = fetch_chapter(session, api_name, chapter_no)
                if len(verses) != expected:
                    failures.append(
                        f"{name} {chapter_no}: got {len(verses)} verses, "
                        f"bible_structure says {expected}")
                chapters[chapter_no] = verses
                total_chapters += 1
                total_verses += len(verses)
            bible[api_name] = chapters
            print(f"{name}: {len(chapters)} chapters", flush=True)
    if failures:
        print("\nCOUNT MISMATCHES - file NOT written:")
        for f in failures:
            print(" ", f)
        sys.exit(1)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(bible, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    size = os.path.getsize(OUT_PATH)
    print(f"\nWrote {OUT_PATH}")
    print(f"{len(bible)} books, {total_chapters} chapters, "
          f"{total_verses} verses, {size/1e6:.2f} MB")


if __name__ == "__main__":
    main()
