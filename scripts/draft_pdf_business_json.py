from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Iterable


RULE_PATTERNS = [
    ("prohibition", re.compile(r"(禁止|してはならない|不可|禁止する|must not|shall not|prohibit)", re.IGNORECASE)),
    ("obligation", re.compile(r"(必要|しなければならない|すること|義務|必須|must|shall|required)", re.IGNORECASE)),
    ("permission", re.compile(r"(できる|可能|許可|認める|may|can|permitted)", re.IGNORECASE)),
    ("condition", re.compile(r"(場合|とき|条件|ただし|if|when|unless)", re.IGNORECASE)),
]


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def iter_blocks(intermediate: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for page in intermediate.get("pages", []):
        if not isinstance(page, dict):
            continue
        page_num = page.get("page")
        for block in page.get("text_blocks", []):
            if not isinstance(block, dict):
                continue
            yield {
                "page": page_num,
                "id": block.get("id"),
                "text": str(block.get("text", "")).strip(),
                "block_type": block.get("block_type"),
            }


def detect_rule_type(text: str) -> str | None:
    for rule_type, pattern in RULE_PATTERNS:
        if pattern.search(text):
            return rule_type
    return None


def is_revision_like(text: str) -> bool:
    return bool(re.search(r"(改定|改訂|更新|revision|version|履歴|施行|制定)", text, re.IGNORECASE))


def is_definition_like(text: str) -> bool:
    return bool(re.search(r"(定義|とは|means|definition)", text, re.IGNORECASE))


def is_procedure_like(text: str) -> bool:
    return bool(re.search(r"(手順|申請|承認|報告|確認|procedure|step|submit|approve)", text, re.IGNORECASE))


def new_section(block: dict[str, Any]) -> dict[str, Any]:
    text = block["text"]
    number = None
    title = text
    match = re.match(r"^((?:第[一二三四五六七八九十百千0-9０-９]+[章節条])|(?:[0-9０-９]+[.．、]))\s*(.*)$", text)
    if match:
        number = match.group(1)
        title = match.group(2).strip() or text
    return {
        "number": number,
        "title": title,
        "body": "",
        "children": [],
        "source_page": int(block["page"]),
        "source_block_ids": [block["id"]],
    }


def append_to_section(section: dict[str, Any], block: dict[str, Any]) -> None:
    text = block["text"]
    if not text:
        return
    section["body"] = (section.get("body", "") + "\n" + text).strip()
    if block["id"] not in section["source_block_ids"]:
        section["source_block_ids"].append(block["id"])


def draft_business_json(intermediate: dict[str, Any]) -> dict[str, Any]:
    blocks = [block for block in iter_blocks(intermediate) if block.get("id") and block.get("text")]
    title = blocks[0]["text"] if blocks else Path(str(intermediate.get("source_file", "document"))).stem

    sections: list[dict[str, Any]] = []
    rules: list[dict[str, Any]] = []
    definitions: list[dict[str, Any]] = []
    procedures: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []
    revision_history: list[dict[str, Any]] = []

    current_section: dict[str, Any] | None = None
    for block in blocks:
        text = block["text"]
        block_type = block.get("block_type")
        if block_type == "heading_candidate" or current_section is None:
            current_section = new_section(block)
            sections.append(current_section)
        else:
            append_to_section(current_section, block)

        rule_type = detect_rule_type(text)
        if rule_type:
            rules.append(
                {
                    "type": rule_type,
                    "text": text,
                    "source_page": int(block["page"]),
                    "source_block_ids": [block["id"]],
                }
            )

        if is_definition_like(text):
            definitions.append(
                {
                    "term": None,
                    "text": text,
                    "source_page": int(block["page"]),
                    "source_block_ids": [block["id"]],
                }
            )

        if is_procedure_like(text):
            procedures.append(
                {
                    "title": None,
                    "steps": [text],
                    "text": text,
                    "source_page": int(block["page"]),
                    "source_block_ids": [block["id"]],
                }
            )

        if re.search(r"(ただし|例外|except|exception)", text, re.IGNORECASE):
            exceptions.append(
                {
                    "text": text,
                    "source_page": int(block["page"]),
                    "source_block_ids": [block["id"]],
                }
            )

        if is_revision_like(text):
            revision_history.append(
                {
                    "date": None,
                    "version": None,
                    "text": text,
                    "source_page": int(block["page"]),
                    "source_block_ids": [block["id"]],
                }
            )

    return {
        "document_title": title,
        "version": None,
        "sections": sections,
        "rules": rules,
        "definitions": definitions,
        "procedures": procedures,
        "exceptions": exceptions,
        "revision_history": revision_history,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Create a deterministic, low-quality business.json draft from intermediate.json. "
            "This is for validator smoke tests and LLM prompt baselining, not final extraction quality."
        )
    )
    parser.add_argument("--dir", help="Output directory containing intermediate.json.")
    parser.add_argument("--intermediate", help="Path to intermediate.json.")
    parser.add_argument("--out", help="Output business.json path. Defaults to <dir>/business.json.")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_arg_parser().parse_args(list(argv) if argv is not None else None)
    if args.dir:
        base = Path(args.dir)
        intermediate_path = base / "intermediate.json"
        out_path = Path(args.out) if args.out else base / "business.json"
    elif args.intermediate:
        intermediate_path = Path(args.intermediate)
        out_path = Path(args.out) if args.out else intermediate_path.with_name("business.json")
    else:
        raise SystemExit("--dir or --intermediate is required")

    if not intermediate_path.exists():
        raise SystemExit(f"intermediate not found: {intermediate_path}")

    business = draft_business_json(load_json(intermediate_path))
    write_json(out_path, business)
    print(out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
