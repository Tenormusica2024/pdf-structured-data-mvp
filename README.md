# PDF Structured Data MVP

Windows社内PC制約下で、PDFを中間構造JSONと業務JSONへ変換するためのローカル実行MVPです。

## 特徴

- 外部SaaS/APIなし
- 有料APIなし
- アカウント登録なし
- モデルDLなし
- Ghostscript / Java / Tesseract 等の外部exeなし
- Python package依存のみ
- PDF本文のsource traceを保持

Note: `pdfplumber` depends on `pypdfium2`, so a PDFium native wheel may be installed as a Python package dependency. No separate exe installer is required.

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\scripts\pdf_structurizer.py --check-deps
.\.venv\Scripts\python.exe .\scripts\run_pdf_struct_pipeline.py path\to\input.pdf --out .\outputs\pdf-structured --extract-images --compact-prompt --draft-business
```

## Main Outputs

```text
outputs/pdf-structured/{pdf_basename}/
  intermediate.json
  business_input.json
  business_prompt.md
  business.json
  extraction_report.json
  pipeline_summary.json
  images/
  logs/run.log
```

## Important

`outputs/` may contain PDF-derived text and should not be committed.

## Docs

- `pdf-structured-data-pipeline-readme-2026-05-09.md`
- `pdf-structured-data-pipeline-design-2026-05-09.md`
- `pdf-structured-data-pipeline-runbook-2026-05-09.md`
- `pdf-structured-data-pipeline-dependency-approval-note-2026-05-09.md`
- `pdf-structured-data-pipeline-wheelhouse-runbook-2026-05-09.md`
- `pdf-structured-data-pipeline-poc-checklist-2026-05-09.md`
