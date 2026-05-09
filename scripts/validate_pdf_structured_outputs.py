from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


BLOCK_ID_RE = re.compile(r"^p(?P<page>\d+)-b(?P<idx>\d+)$")
WORD_ID_RE = re.compile(r"^p(?P<page>\d+)-w(?P<idx>\d+)$")
TABLE_ID_RE = re.compile(r"^p(?P<page>\d+)-t(?P<idx>\d+)$")
IMAGE_ID_RE = re.compile(r"^p(?P<page>\d+)-img(?P<idx>\d+)$")


@dataclass
class ValidationContext:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def is_list(value: Any) -> bool:
    return isinstance(value, list)


def is_dict(value: Any) -> bool:
    return isinstance(value, dict)


def check_required_object(ctx: ValidationContext, data: Any, keys: Iterable[str], path: str) -> bool:
    if not isinstance(data, dict):
        ctx.error(f"{path}: expected object")
        return False
    for key in keys:
        if key not in data:
            ctx.error(f"{path}: missing required key '{key}'")
    return True


def validate_bbox(ctx: ValidationContext, bbox: Any, path: str) -> None:
    if bbox is None:
        return
    if not isinstance(bbox, list) or len(bbox) != 4:
        ctx.error(f"{path}: bbox must be null or length-4 array")
        return
    for i, value in enumerate(bbox):
        if value is not None and not isinstance(value, (int, float)):
            ctx.error(f"{path}: bbox[{i}] must be number or null")


def collect_intermediate_refs(ctx: ValidationContext, intermediate: dict[str, Any]) -> dict[str, Any]:
    required = ["source_file", "source_hash", "generated_at", "parser", "pdf", "pages"]
    check_required_object(ctx, intermediate, required, "intermediate")

    pages = intermediate.get("pages", [])
    if not isinstance(pages, list):
        ctx.error("intermediate.pages: expected array")
        pages = []

    page_numbers: set[int] = set()
    block_ids: set[str] = set()
    word_ids: set[str] = set()
    table_ids: set[str] = set()
    image_ids: set[str] = set()
    warnings_by_page: dict[int, list[str]] = {}

    for page_index, page in enumerate(pages):
        path = f"intermediate.pages[{page_index}]"
        if not check_required_object(
            ctx,
            page,
            ["page", "width", "height", "text_blocks", "words", "tables", "images", "warnings"],
            path,
        ):
            continue

        page_num = page.get("page")
        if not isinstance(page_num, int) or page_num < 1:
            ctx.error(f"{path}.page: expected positive integer")
            continue
        if page_num in page_numbers:
            ctx.error(f"{path}.page: duplicate page number {page_num}")
        page_numbers.add(page_num)

        for collection_name, regex, target_set in [
            ("text_blocks", BLOCK_ID_RE, block_ids),
            ("words", WORD_ID_RE, word_ids),
            ("tables", TABLE_ID_RE, table_ids),
            ("images", IMAGE_ID_RE, image_ids),
        ]:
            collection = page.get(collection_name, [])
            if not isinstance(collection, list):
                ctx.error(f"{path}.{collection_name}: expected array")
                continue
            for item_index, item in enumerate(collection):
                item_path = f"{path}.{collection_name}[{item_index}]"
                if not isinstance(item, dict):
                    ctx.error(f"{item_path}: expected object")
                    continue
                item_id = item.get("id")
                if not isinstance(item_id, str) or not regex.match(item_id):
                    ctx.error(f"{item_path}.id: invalid id '{item_id}'")
                    continue
                id_page = int(regex.match(item_id).group("page"))  # type: ignore[union-attr]
                if id_page != page_num:
                    ctx.error(f"{item_path}.id: page id {id_page} does not match page {page_num}")
                if item_id in target_set:
                    ctx.error(f"{item_path}.id: duplicate id '{item_id}'")
                target_set.add(item_id)
                validate_bbox(ctx, item.get("bbox"), f"{item_path}.bbox")

        for block_index, block in enumerate(page.get("text_blocks", []) if isinstance(page.get("text_blocks"), list) else []):
            if not isinstance(block, dict):
                continue
            text = block.get("text")
            if not isinstance(text, str) or not text.strip():
                ctx.warn(f"{path}.text_blocks[{block_index}]: empty text")
            for word_id in block.get("word_ids", []) or []:
                if word_id not in word_ids:
                    ctx.warn(f"{path}.text_blocks[{block_index}].word_ids: unknown word id '{word_id}'")

        warnings = page.get("warnings", [])
        if isinstance(warnings, list):
            warnings_by_page[page_num] = [str(w) for w in warnings]
        else:
            ctx.error(f"{path}.warnings: expected array")

    return {
        "page_numbers": page_numbers,
        "block_ids": block_ids,
        "word_ids": word_ids,
        "table_ids": table_ids,
        "image_ids": image_ids,
        "warnings_by_page": warnings_by_page,
    }


def iter_business_items(data: Any, path: str = "business") -> Iterable[tuple[str, dict[str, Any]]]:
    if isinstance(data, dict):
        yield path, data
        for key, value in data.items():
            if key == "children" and isinstance(value, list):
                for index, child in enumerate(value):
                    yield from iter_business_items(child, f"{path}.children[{index}]")
            elif key in {"sections", "rules", "definitions", "procedures", "exceptions", "revision_history"} and isinstance(value, list):
                for index, child in enumerate(value):
                    yield from iter_business_items(child, f"{path}.{key}[{index}]")


def validate_business(ctx: ValidationContext, business: dict[str, Any], refs: dict[str, Any]) -> None:
    required = [
        "document_title",
        "version",
        "sections",
        "rules",
        "definitions",
        "procedures",
        "exceptions",
        "revision_history",
    ]
    check_required_object(ctx, business, required, "business")

    for key in ["sections", "rules", "definitions", "procedures", "exceptions", "revision_history"]:
        if key in business and not isinstance(business[key], list):
            ctx.error(f"business.{key}: expected array")

    page_numbers: set[int] = refs["page_numbers"]
    block_ids: set[str] = refs["block_ids"]

    # Root object itself does not need source refs. All nested extraction items do.
    for path, item in iter_business_items(business):
        if path == "business":
            continue
        source_page = item.get("source_page")
        source_block_ids = item.get("source_block_ids")
        if not isinstance(source_page, int):
            ctx.error(f"{path}.source_page: missing or not integer")
        elif source_page not in page_numbers:
            ctx.error(f"{path}.source_page: page {source_page} not found in intermediate")

        if not isinstance(source_block_ids, list) or not source_block_ids:
            ctx.error(f"{path}.source_block_ids: missing or empty")
            continue
        for block_id in source_block_ids:
            if not isinstance(block_id, str):
                ctx.error(f"{path}.source_block_ids: non-string block id {block_id!r}")
            elif block_id not in block_ids:
                ctx.error(f"{path}.source_block_ids: unknown block id '{block_id}'")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate PDF intermediate/business JSON outputs.")
    parser.add_argument("--dir", help="Output directory containing intermediate.json and optionally business.json.")
    parser.add_argument("--intermediate", help="Path to intermediate.json.")
    parser.add_argument("--business", help="Path to business.json.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable validation report.")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_arg_parser().parse_args(list(argv) if argv is not None else None)
    if args.dir:
        base = Path(args.dir)
        intermediate_path = base / "intermediate.json"
        business_path = base / "business.json"
    elif args.intermediate:
        intermediate_path = Path(args.intermediate)
        business_path = Path(args.business) if args.business else None
    else:
        raise SystemExit("--dir or --intermediate is required")

    ctx = ValidationContext()
    if not intermediate_path.exists():
        ctx.error(f"intermediate not found: {intermediate_path}")
        refs = {
            "page_numbers": set(),
            "block_ids": set(),
            "word_ids": set(),
            "table_ids": set(),
            "image_ids": set(),
            "warnings_by_page": {},
        }
    else:
        refs = collect_intermediate_refs(ctx, load_json(intermediate_path))

    business_checked = False
    if business_path and business_path.exists():
        business_checked = True
        validate_business(ctx, load_json(business_path), refs)
    elif business_path:
        ctx.warn(f"business not found: {business_path}")

    report = {
        "ok": not ctx.errors,
        "intermediate": str(intermediate_path),
        "business": str(business_path) if business_path else None,
        "business_checked": business_checked,
        "counts": {
            "pages": len(refs["page_numbers"]),
            "blocks": len(refs["block_ids"]),
            "words": len(refs["word_ids"]),
            "tables": len(refs["table_ids"]),
            "images": len(refs["image_ids"]),
            "errors": len(ctx.errors),
            "warnings": len(ctx.warnings),
        },
        "errors": ctx.errors,
        "warnings": ctx.warnings,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"ok: {report['ok']}")
        print(f"counts: {report['counts']}")
        for error in ctx.errors:
            print(f"ERROR: {error}")
        for warning in ctx.warnings:
            print(f"WARN: {warning}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
