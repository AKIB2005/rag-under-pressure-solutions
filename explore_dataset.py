import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

import pymupdf


def main():
    parser = argparse.ArgumentParser(description="Check the NCERT Biology PDF and page inventories.")
    parser.add_argument("--dataset", required=True, type=Path, help="Path to NCERT_RAG_DATA")
    parser.add_argument("--manifest", required=True, type=Path, help="Public chapter manifest JSON")
    parser.add_argument("--pages", required=True, type=Path, help="Public page registry JSONL")
    args = parser.parse_args()
    errors = []

    try:
        with args.manifest.open(encoding="utf-8") as stream:
            manifest = json.load(stream)
        documents = manifest["documents"]
        if not isinstance(documents, list):
            raise ValueError("documents must be a list")
        by_id = {}
        paths = set()
        for doc in documents:
            doc_id = doc["document_id"]
            if not isinstance(doc_id, str) or not doc_id or doc_id in by_id:
                raise ValueError(f"invalid or duplicate document ID: {doc_id!r}")
            if type(doc["class"]) is not int or doc["class"] not in (11, 12) or type(doc["chapter_number"]) is not int or doc["chapter_number"] < 1 or type(doc["physical_page_count"]) is not int or doc["physical_page_count"] < 1:
                raise ValueError(f"invalid class or page count for {doc_id}")
            path = PurePosixPath(doc["relative_path"])
            if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "NCERT_RAG_DATA":
                raise ValueError(f"invalid relative path for {doc_id}: {path}")
            path_key = str(path).casefold()
            if path_key in paths:
                raise ValueError(f"duplicate document path: {path}")
            paths.add(path_key)
            by_id[doc_id] = doc
        corpus = manifest["corpus_version"]
        if not isinstance(corpus, str) or not corpus:
            raise ValueError("invalid corpus_version")
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"ERROR: Invalid manifest: {exc}", file=sys.stderr)
        return 2

    ids = Counter()
    positions = Counter()
    try:
        with args.pages.open(encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                try:
                    page = json.loads(line)
                    page_id = page["page_id"]
                    doc_id = page["document_id"]
                    number = page["physical_page_number"]
                    if not isinstance(page_id, str) or not page_id or not isinstance(doc_id, str) or type(number) is not int or number < 1:
                        raise ValueError("invalid page ID, document ID or one-based position")
                    ids[page_id] += 1
                    positions[(doc_id, number)] += 1
                    if doc_id not in by_id:
                        errors.append(f"Unknown document ID at line {line_no}: {doc_id}")
                    else:
                        doc = by_id[doc_id]
                        canonical = f"{corpus}-C{doc['class']}-BIO-CH{doc['chapter_number']:02d}-{doc_id}-P{number:04d}"
                        if page_id != canonical:
                            errors.append(f"Invalid Page ID at line {line_no}: {page_id} (expected {canonical})")
                except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                    errors.append(f"Malformed registry line {line_no}: {exc}")
    except (OSError, UnicodeError) as exc:
        print(f"ERROR: Cannot read page registry: {exc}", file=sys.stderr)
        return 2

    expected_paths = {str(PurePosixPath(doc["relative_path"])).casefold() for doc in documents}
    if args.dataset.is_dir():
        for path in args.dataset.rglob("*"):
            if path.is_file() and path.suffix.lower() == ".pdf":
                relative = PurePosixPath("NCERT_RAG_DATA", *path.relative_to(args.dataset).parts)
                if str(relative).casefold() not in expected_paths:
                    errors.append(f"Unexpected PDF: {path}")

    totals = defaultdict(lambda: [0, 0])
    actual_counts = {}
    for doc_id, doc in by_id.items():
        path = args.dataset.joinpath(*PurePosixPath(doc["relative_path"]).parts[1:])
        try:
            with pymupdf.open(path) as pdf:
                count = len(pdf)
            actual_counts[doc_id] = count
            totals[doc["class"]][0] += 1
            totals[doc["class"]][1] += count
            if count != doc["physical_page_count"]:
                errors.append(f"Page-count mismatch: {doc_id}: actual {count}, manifest {doc['physical_page_count']}")
        except (OSError, RuntimeError, ValueError) as exc:
            errors.append(f"Cannot open PDF: {path} ({exc})")

    missing = 0
    for doc_id, doc in by_id.items():
        count = actual_counts.get(doc_id, doc["physical_page_count"])
        for number in range(1, count + 1):
            if not positions[(doc_id, number)]:
                missing += 1
                errors.append(f"Missing page position: {doc_id} page {number}")
    for (doc_id, number), count in positions.items():
        if count > 1:
            errors.append(f"Duplicate page position: {doc_id} page {number} ({count} entries)")
        if doc_id in by_id and number > actual_counts.get(doc_id, by_id[doc_id]["physical_page_count"]):
            errors.append(f"Out-of-range page position: {doc_id} page {number}")
    for page_id, count in ids.items():
        if count > 1:
            errors.append(f"Duplicate Page ID: {page_id} ({count} entries)")

    for error in errors:
        print(f"ERROR: {error}")
    print(f"Corpus: {corpus}")
    for cls in (11, 12):
        print(f"Class {cls}: {totals[cls][0]} PDFs, {totals[cls][1]} pages")
    print(f"Total: {sum(v[0] for v in totals.values())} PDFs, {sum(v[1] for v in totals.values())} pages")
    print(f"Unique Page IDs: {len(ids)}; missing positions: {missing}; duplicate IDs: {sum(c - 1 for c in ids.values() if c > 1)}; duplicate positions: {sum(c - 1 for c in positions.values() if c > 1)}")
    print(f"Diagnostics: {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
