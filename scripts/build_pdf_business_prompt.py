from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TEMPLATE = ROOT / "prompts" / "pdf_business_json_prompt_template.md"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build an LLM prompt from a PDF business_input.json file.")
    parser.add_argument("--dir", help="Output directory containing business_input.json.")
    parser.add_argument("--input", help="Path to business_input.json.")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="Prompt template path.")
    parser.add_argument("--out", help="Output prompt markdown path. Defaults to <dir>/business_prompt.md.")
    parser.add_argument("--compact", action="store_true", help="Minify embedded JSON to reduce prompt size.")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_arg_parser().parse_args(list(argv) if argv is not None else None)

    if args.dir:
        base = Path(args.dir)
        input_path = base / "business_input.json"
        out_path = Path(args.out) if args.out else base / "business_prompt.md"
    elif args.input:
        input_path = Path(args.input)
        out_path = Path(args.out) if args.out else input_path.with_name("business_prompt.md")
    else:
        raise SystemExit("--dir or --input is required")

    template_path = Path(args.template)
    if not input_path.exists():
        raise SystemExit(f"business_input.json not found: {input_path}")
    if not template_path.exists():
        raise SystemExit(f"template not found: {template_path}")

    business_input = json.loads(input_path.read_text(encoding="utf-8"))
    if args.compact:
        embedded = json.dumps(business_input, ensure_ascii=False, separators=(",", ":"))
    else:
        embedded = json.dumps(business_input, ensure_ascii=False, indent=2)

    template = template_path.read_text(encoding="utf-8")
    prompt = template.replace("{{BUSINESS_INPUT_JSON}}", embedded)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(prompt, encoding="utf-8")
    print(out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
