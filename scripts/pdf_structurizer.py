from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import logging
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Dependency:
    module: str
    package: str
    required: bool = True


DEPENDENCIES = [
    Dependency("pdfplumber", "pdfplumber"),
    Dependency("pdfminer", "pdfminer.six"),
    Dependency("pypdf", "pypdf"),
]


def setup_logging(debug: bool, log_path: Path | None = None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_path, encoding="utf-8"))

    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
    )
    # pdfminer can emit extremely verbose object-level traces at DEBUG.
    # Keep dependency internals quiet even when this CLI is in debug mode.
    logging.getLogger("pdfminer").setLevel(logging.WARNING)
    logging.getLogger("pypdf").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)


def dependency_status() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dep in DEPENDENCIES:
        available = importlib.util.find_spec(dep.module) is not None
        version = None
        if available:
            try:
                version = metadata.version(dep.package)
            except metadata.PackageNotFoundError:
                version = "unknown"
        rows.append(
            {
                "module": dep.module,
                "package": dep.package,
                "required": dep.required,
                "available": available,
                "version": version,
            }
        )
    return rows


def ensure_dependencies() -> None:
    missing = [row["package"] for row in dependency_status() if row["required"] and not row["available"]]
    if missing:
        joined = ", ".join(missing)
        raise RuntimeError(
            f"Missing required Python packages: {joined}. "
            "Install them only after internal approval, e.g. from an approved wheelhouse."
        )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_version(package: str) -> str:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "unknown"


def safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return None


def bbox_from_obj(obj: dict[str, Any]) -> list[float] | None:
    keys = ("x0", "top", "x1", "bottom")
    values = [safe_float(obj.get(key)) for key in keys]
    if any(value is None for value in values):
        return None
    return [value for value in values if value is not None]


def normalize_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s+\n", "\n", text)
    return text.strip()


def classify_line(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return "empty"
    if re.match(r"^(第[一二三四五六七八九十百千0-9０-９]+[章節条]|[0-9０-９]+[.．、])", stripped):
        return "heading_candidate"
    if re.match(r"^[（(]?[0-9０-９一二三四五六七八九十]+[）).．、]", stripped):
        return "list_item_candidate"
    if len(stripped) <= 40 and re.search(r"(規程|規則|手順|要領|方針|総則|目的|適用|定義)$", stripped):
        return "heading_candidate"
    return "text"


def parse_page_range(spec: str | None, page_count: int) -> set[int] | None:
    if not spec:
        return None
    selected: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            left, right = part.split("-", 1)
            start = int(left)
            end = int(right)
            if start > end:
                raise ValueError(f"Invalid page range: {part}")
            selected.update(range(start, end + 1))
        else:
            selected.add(int(part))
    invalid = [page for page in selected if page < 1 or page > page_count]
    if invalid:
        raise ValueError(f"Page range includes invalid pages: {invalid}; page_count={page_count}")
    return selected


def group_words_into_blocks(words: list[dict[str, Any]], page_num: int, y_tolerance: float = 3.0) -> list[dict[str, Any]]:
    if not words:
        return []

    sorted_words = sorted(
        words,
        key=lambda w: (float(w.get("top", 0.0)), float(w.get("x0", 0.0))),
    )
    lines: list[list[dict[str, Any]]] = []

    for word in sorted_words:
        top = float(word.get("top", 0.0))
        if not lines:
            lines.append([word])
            continue
        last_line = lines[-1]
        last_top = sum(float(w.get("top", 0.0)) for w in last_line) / max(len(last_line), 1)
        if abs(top - last_top) <= y_tolerance:
            last_line.append(word)
        else:
            lines.append([word])

    blocks: list[dict[str, Any]] = []
    for idx, line in enumerate(lines, start=1):
        line_sorted = sorted(line, key=lambda w: float(w.get("x0", 0.0)))
        text = normalize_text(" ".join(str(w.get("text", "")) for w in line_sorted))
        if not text:
            continue
        x0 = min(float(w.get("x0", 0.0)) for w in line_sorted)
        top = min(float(w.get("top", 0.0)) for w in line_sorted)
        x1 = max(float(w.get("x1", 0.0)) for w in line_sorted)
        bottom = max(float(w.get("bottom", 0.0)) for w in line_sorted)
        blocks.append(
            {
                "id": f"p{page_num}-b{idx}",
                "text": text,
                "bbox": [round(x0, 3), round(top, 3), round(x1, 3), round(bottom, 3)],
                "block_type": classify_line(text),
                "word_ids": [str(w.get("_word_id")) for w in line_sorted if w.get("_word_id")],
            }
        )
    return blocks


def table_to_record(table: Any, page_num: int, table_index: int) -> dict[str, Any]:
    warnings: list[str] = []
    bbox = [round(float(v), 3) for v in getattr(table, "bbox", [])] if getattr(table, "bbox", None) else None
    rows: list[list[str | None]] = []
    cells: list[Any] = []

    try:
        rows = table.extract() or []
    except Exception as exc:  # pragma: no cover - depends on input PDF internals
        warnings.append(f"table_extract_error:{type(exc).__name__}")

    raw_cells = getattr(table, "cells", []) or []
    for cell in raw_cells:
        if isinstance(cell, (tuple, list)):
            cells.append([safe_float(v) for v in cell])
        else:
            cells.append(str(cell))

    cell_values = [cell for row in rows for cell in row]
    total_cell_count = len(cell_values)
    non_empty_cell_count = sum(1 for cell in cell_values if str(cell or "").strip())
    empty_cell_ratio = (
        round((total_cell_count - non_empty_cell_count) / total_cell_count, 3)
        if total_cell_count
        else None
    )
    if total_cell_count == 0:
        warnings.append("table_has_no_extracted_cells")
    elif non_empty_cell_count <= 1:
        warnings.append("table_mostly_empty")
    elif empty_cell_ratio is not None and empty_cell_ratio >= 0.7:
        warnings.append("table_high_empty_cell_ratio")

    record = {
        "id": f"p{page_num}-t{table_index}",
        "bbox": bbox,
        "rows": rows,
        "cells": cells,
        "quality": {
            "row_count": len(rows),
            "total_cell_count": total_cell_count,
            "non_empty_cell_count": non_empty_cell_count,
            "empty_cell_ratio": empty_cell_ratio,
        },
    }
    if warnings:
        record["warnings"] = warnings
    return record


def image_meta_to_record(image: dict[str, Any], page_num: int, image_index: int, path: str | None = None) -> dict[str, Any]:
    keys_to_keep = [
        "name",
        "stream",
        "srcsize",
        "colorspace",
        "bits",
        "imagemask",
        "object_type",
    ]
    record: dict[str, Any] = {
        "id": f"p{page_num}-img{image_index}",
        "path": path,
        "bbox": bbox_from_obj(image),
    }
    for key in keys_to_keep:
        if key in image and key != "stream":
            value = image.get(key)
            if isinstance(value, (str, int, float, bool)) or value is None:
                record[key] = value
            else:
                record[key] = str(value)
    return record


def extract_pypdf_images(pdf_path: Path, output_dir: Path, selected_pages: set[int] | None) -> dict[int, list[str]]:
    from pypdf import PdfReader

    output_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(pdf_path))
    saved: dict[int, list[str]] = {}

    for page_index, page in enumerate(reader.pages, start=1):
        if selected_pages is not None and page_index not in selected_pages:
            continue
        page_saved: list[str] = []
        images = getattr(page, "images", []) or []
        for image_index, image_file in enumerate(images, start=1):
            name = getattr(image_file, "name", None) or f"image_{image_index}.bin"
            suffix = Path(name).suffix or ".bin"
            safe_name = f"p{page_index:03d}_img{image_index:03d}{suffix}"
            target = output_dir / safe_name
            try:
                data = getattr(image_file, "data", None)
                if data is None:
                    pil_image = getattr(image_file, "image", None)
                    if pil_image is not None:
                        target = target.with_suffix(".png")
                        pil_image.save(target)
                    else:
                        continue
                else:
                    target.write_bytes(data)
                page_saved.append(str(target.relative_to(output_dir.parent).as_posix()))
            except Exception as exc:  # pragma: no cover - depends on input PDF internals
                logging.warning("Failed to save embedded image page=%s index=%s: %s", page_index, image_index, exc)
        saved[page_index] = page_saved
    return saved


def get_pdf_metadata(pdf_path: Path) -> dict[str, Any]:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    metadata_obj = reader.metadata or {}
    metadata_dict: dict[str, Any] = {}
    for key, value in dict(metadata_obj).items():
        metadata_dict[str(key).lstrip("/")] = str(value)
    return {
        "page_count": len(reader.pages),
        "metadata": metadata_dict,
    }


def compact_business_input(intermediate: dict[str, Any]) -> dict[str, Any]:
    pages: list[dict[str, Any]] = []
    for page in intermediate.get("pages", []):
        if not isinstance(page, dict):
            continue
        blocks = page.get("text_blocks", [])
        block_rows = []
        if isinstance(blocks, list):
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                block_rows.append(
                    {
                        "id": block.get("id"),
                        "text": block.get("text"),
                        "block_type": block.get("block_type"),
                        "bbox": block.get("bbox"),
                    }
                )
        pages.append(
            {
                "page": page.get("page"),
                "text_blocks": block_rows,
                "tables": page.get("tables", []),
                "images": page.get("images", []),
                "warnings": page.get("warnings", []),
            }
        )

    return {
        "source_file": intermediate.get("source_file"),
        "source_hash": intermediate.get("source_hash"),
        "business_json_instruction": (
            "社内ルール文書として章・節・条項・ルール・手順・例外・定義へ階層化する。"
            "各要素には必ず source_page と source_block_ids を残す。"
        ),
        "pages": pages,
    }


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def extract_pdf(
    pdf_path: Path,
    out_root: Path,
    extract_images: bool,
    extract_tables: bool,
    pages_spec: str | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    ensure_dependencies()

    import pdfplumber

    pdf_path = pdf_path.resolve()
    if not pdf_path.exists():
        raise FileNotFoundError(pdf_path)
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file: {pdf_path}")

    pdf_info = get_pdf_metadata(pdf_path)
    page_count = int(pdf_info["page_count"])
    selected_pages = parse_page_range(pages_spec, page_count)
    out_dir = out_root / pdf_path.stem
    images_dir = out_dir / "images"

    saved_images_by_page: dict[int, list[str]] = {}
    if extract_images:
        saved_images_by_page = extract_pypdf_images(pdf_path, images_dir, selected_pages)

    pages: list[dict[str, Any]] = []
    report = {
        "source_file": str(pdf_path),
        "source_hash": sha256_file(pdf_path),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "page_count": page_count,
        "selected_pages": sorted(selected_pages) if selected_pages is not None else "all",
        "warnings": [],
    }

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            if selected_pages is not None and page_num not in selected_pages:
                continue

            page_warnings: list[str] = []
            logging.info("Extracting page %s/%s", page_num, page_count)

            try:
                raw_words = page.extract_words(use_text_flow=True, keep_blank_chars=False) or []
                raw_words = [
                    {
                        **word,
                        "_word_id": f"p{page_num}-w{word_index}",
                    }
                    for word_index, word in enumerate(raw_words, start=1)
                ]
            except Exception as exc:
                raw_words = []
                page_warnings.append(f"word_extraction_failed:{type(exc).__name__}")

            words: list[dict[str, Any]] = []
            for word in raw_words:
                words.append(
                    {
                        "id": word.get("_word_id"),
                        "text": word.get("text", ""),
                        "bbox": bbox_from_obj(word),
                    }
                )

            text_blocks = group_words_into_blocks(raw_words, page_num)
            if not text_blocks:
                try:
                    fallback_text = normalize_text(page.extract_text() or "")
                except Exception as exc:
                    fallback_text = ""
                    page_warnings.append(f"text_extraction_failed:{type(exc).__name__}")
                if fallback_text:
                    text_blocks.append(
                        {
                            "id": f"p{page_num}-b1",
                            "text": fallback_text,
                            "bbox": None,
                            "block_type": "text",
                            "word_ids": [],
                        }
                    )
                else:
                    page_warnings.append("no_text_layer_detected")
                    page_warnings.append("possible_scanned_page")

            tables: list[dict[str, Any]] = []
            if extract_tables:
                try:
                    found_tables = page.find_tables() or []
                    for table_index, table in enumerate(found_tables, start=1):
                        table_record = table_to_record(table, page_num, table_index)
                        tables.append(table_record)
                        for warning in table_record.get("warnings", []):
                            page_warnings.append(f"{table_record['id']}:{warning}")
                except Exception as exc:
                    page_warnings.append(f"table_extraction_failed:{type(exc).__name__}")

            image_paths = saved_images_by_page.get(page_num, [])
            image_records: list[dict[str, Any]] = []
            for image_index, image in enumerate(page.images or [], start=1):
                path = image_paths[image_index - 1] if image_index <= len(image_paths) else None
                image_records.append(image_meta_to_record(image, page_num, image_index, path=path))
            if (page.images or []) and extract_images and not image_paths:
                page_warnings.append("image_metadata_found_but_save_failed")

            if len(raw_words) < 3 and not image_records:
                page_warnings.append("low_text_density")

            pages.append(
                {
                    "page": page_num,
                    "width": safe_float(page.width),
                    "height": safe_float(page.height),
                    "text_blocks": text_blocks,
                    "words": words,
                    "tables": tables,
                    "images": image_records,
                    "warnings": sorted(set(page_warnings)),
                }
            )

    intermediate = {
        "source_file": str(pdf_path),
        "source_hash": report["source_hash"],
        "generated_at": report["generated_at"],
        "parser": {
            "name": "pdf_structurizer",
            "version": "0.1",
            "components": {
                "pdfplumber": package_version("pdfplumber"),
                "pdfminer.six": package_version("pdfminer.six"),
                "pypdf": package_version("pypdf"),
            },
        },
        "pdf": pdf_info,
        "pages": pages,
    }

    page_warning_counts: dict[str, int] = {}
    for page in pages:
        for warning in page.get("warnings", []):
            page_warning_counts[warning] = page_warning_counts.get(warning, 0) + 1
    report["warning_counts"] = page_warning_counts
    report["processed_pages"] = len(pages)

    return intermediate, report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert an internal PDF into intermediate JSON for downstream LLM structuring.",
    )
    parser.add_argument("pdf", nargs="?", help="Input PDF path.")
    parser.add_argument("--out", default=str(ROOT / "outputs" / "pdf-structured"), help="Output root directory.")
    parser.add_argument("--extract-images", action="store_true", help="Save embedded images when possible.")
    parser.add_argument("--no-tables", action="store_true", help="Disable pdfplumber table extraction.")
    parser.add_argument("--pages", help="Page range, e.g. 1-5 or 1,3,7-9.")
    parser.add_argument("--business-json", action="store_true", help="Write compact business_input.json for LLM structuring.")
    parser.add_argument("--debug", action="store_true", help="Enable verbose logs.")
    parser.add_argument("--check-deps", action="store_true", help="Print dependency availability and exit.")
    parser.add_argument("--fail-on-warning", action="store_true", help="Exit non-zero if extraction warnings are present.")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.check_deps:
        print(json.dumps({"dependencies": dependency_status()}, ensure_ascii=False, indent=2))
        missing = [row for row in dependency_status() if row["required"] and not row["available"]]
        return 1 if missing else 0

    if not args.pdf:
        parser.error("pdf is required unless --check-deps is used")

    out_root = Path(args.out).resolve()
    pdf_path = Path(args.pdf)
    out_dir = out_root / pdf_path.stem
    setup_logging(args.debug, out_dir / "logs" / "run.log")

    try:
        intermediate, report = extract_pdf(
            pdf_path=pdf_path,
            out_root=out_root,
            extract_images=args.extract_images,
            extract_tables=not args.no_tables,
            pages_spec=args.pages,
        )
        write_json(out_dir / "intermediate.json", intermediate)
        write_json(out_dir / "extraction_report.json", report)
        if args.business_json:
            write_json(out_dir / "business_input.json", compact_business_input(intermediate))

        logging.info("Wrote %s", out_dir / "intermediate.json")
        if report.get("warning_counts"):
            logging.warning("Extraction warnings: %s", report["warning_counts"])
            if args.fail_on_warning:
                return 2
        return 0
    except Exception as exc:
        logging.exception("PDF structuring failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
