from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parent.parent


def run_step(command: list[str], cwd: Path) -> int:
    print("RUN", " ".join(command))
    completed = subprocess.run(command, cwd=str(cwd), text=True)
    return int(completed.returncode)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the local PDF structuring MVP pipeline end-to-end.")
    parser.add_argument("pdf", help="Input PDF path.")
    parser.add_argument("--out", default=str(ROOT / "outputs" / "pdf-structured"), help="Output root directory.")
    parser.add_argument("--pages", help="Page range, e.g. 1-5 or 1,3,7-9.")
    parser.add_argument("--extract-images", action="store_true", help="Save embedded images when possible.")
    parser.add_argument("--no-tables", action="store_true", help="Disable table extraction.")
    parser.add_argument("--compact-prompt", action="store_true", help="Minify embedded JSON in business_prompt.md.")
    parser.add_argument(
        "--draft-business",
        action="store_true",
        help="Generate deterministic draft business.json for smoke testing. This is not a substitute for LLM extraction.",
    )
    parser.add_argument("--fail-on-extraction-warning", action="store_true", help="Fail if extraction_report has warnings.")
    parser.add_argument("--fail-on-validation-warning", action="store_true", help="Fail if validation warnings exist.")
    parser.add_argument("--debug", action="store_true", help="Enable debug logs in extraction step.")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_arg_parser().parse_args(list(argv) if argv is not None else None)
    pdf_path = Path(args.pdf).resolve()
    out_root = Path(args.out).resolve()
    out_dir = out_root / pdf_path.stem
    out_dir.mkdir(parents=True, exist_ok=True)

    python = sys.executable
    extract_cmd = [
        python,
        str(ROOT / "scripts" / "pdf_structurizer.py"),
        str(pdf_path),
        "--out",
        str(out_root),
        "--business-json",
    ]
    if args.extract_images:
        extract_cmd.append("--extract-images")
    if args.no_tables:
        extract_cmd.append("--no-tables")
    if args.pages:
        extract_cmd.extend(["--pages", args.pages])
    if args.debug:
        extract_cmd.append("--debug")
    if args.fail_on_extraction_warning:
        extract_cmd.append("--fail-on-warning")

    rc = run_step(extract_cmd, ROOT)
    if rc != 0:
        return rc

    prompt_cmd = [
        python,
        str(ROOT / "scripts" / "build_pdf_business_prompt.py"),
        "--dir",
        str(out_dir),
    ]
    if args.compact_prompt:
        prompt_cmd.append("--compact")
    rc = run_step(prompt_cmd, ROOT)
    if rc != 0:
        return rc

    if args.draft_business:
        draft_cmd = [
            python,
            str(ROOT / "scripts" / "draft_pdf_business_json.py"),
            "--dir",
            str(out_dir),
        ]
        rc = run_step(draft_cmd, ROOT)
        if rc != 0:
            return rc

    validate_cmd = [
        python,
        str(ROOT / "scripts" / "validate_pdf_structured_outputs.py"),
        "--dir",
        str(out_dir),
        "--json",
    ]
    validation_result = subprocess.run(validate_cmd, cwd=str(ROOT), text=True, capture_output=True)
    print(validation_result.stdout)
    if validation_result.stderr:
        print(validation_result.stderr, file=sys.stderr)
    if validation_result.returncode != 0:
        return int(validation_result.returncode)

    validation_report = json.loads(validation_result.stdout)
    if args.fail_on_validation_warning and validation_report.get("warnings"):
        return 3

    summary = {
        "output_dir": str(out_dir),
        "intermediate": str(out_dir / "intermediate.json"),
        "business_input": str(out_dir / "business_input.json"),
        "business_prompt": str(out_dir / "business_prompt.md"),
        "business": str(out_dir / "business.json") if (out_dir / "business.json").exists() else None,
        "validation_ok": validation_report.get("ok"),
        "validation_counts": validation_report.get("counts"),
    }
    (out_dir / "pipeline_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
