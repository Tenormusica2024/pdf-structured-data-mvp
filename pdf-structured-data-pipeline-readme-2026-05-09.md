---
title_ja: "PDF構造化MVP 入口README v0.1"
aliases:
  - "PDF構造化MVP README"
  - "PDF structured data MVP README"
summary_ja: "社内PDF構造化MVPの目的、最短実行手順、成果物、関連文書への入口をまとめるREADME。"
tags:
  - "topic/document-processing"
  - "topic/pdf-extraction"
  - "topic/readme"
  - "project/curiosity-wiki"
  - "status/draft"
  - "source/conversation"
project_links:
  - "curiosity-wiki"
doc_kind: "README"
freshness_hint: "current"
created: "2026-05-09"
updated: "2026-05-09"
normalization_state: "draft"
---
# PDF構造化MVP 入口README v0.1

## これは何か

Windows社内PC制約下で、社内ルール系PDFを以下へ変換するためのMVP。

```text
PDF
 ↓
intermediate.json
business_input.json
business_prompt.md
business.json
pipeline_summary.json
```

初手では以下を避ける。

- 外部SaaS/API
- 有料ツール
- アカウント登録必須ツール
- モデルDL
- exe導入
- GPL/AGPL懸念が強いツール

## 最短手順

### 1. 依存確認

```powershell
python .\scripts\pdf_structurizer.py --check-deps
```

足りなければ、承認済みwheelhouseまたは社内PyPIから入れる。

```powershell
python -m pip install --no-index --find-links .\wheelhouse -r .\requirements-pdf-structurizer.txt
```

### 2. PDFを処理

```powershell
python .\scripts\run_pdf_struct_pipeline.py path\to\input.pdf `
  --out .\outputs\pdf-structured `
  --extract-images `
  --compact-prompt `
  --draft-business
```

### 3. 検証

```powershell
python .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured\{pdf_basename} --json
```

`ok=true` かつ `errors=0` を確認する。

## LLMを使う場合

`business_prompt.md` を社内Codex/LLMに渡し、JSONのみを出力させる。

保存先:

```text
outputs/pdf-structured/{pdf_basename}/business.json
```

その後、必ず検証する。

```powershell
python .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured\{pdf_basename} --json
```

## 主なファイル

### 実行

```text
scripts/pdf_structurizer.py
scripts/run_pdf_struct_pipeline.py
scripts/build_pdf_business_prompt.py
scripts/draft_pdf_business_json.py
scripts/validate_pdf_structured_outputs.py
requirements-pdf-structurizer.txt
```

### スキーマ/プロンプト

```text
schemas/pdf_intermediate_schema.json
schemas/pdf_business_schema.json
prompts/pdf_business_json_prompt_template.md
```

### 文書

```text
pdf-structured-data-pipeline-design-2026-05-09.md
pdf-structured-data-pipeline-runbook-2026-05-09.md
pdf-structured-data-pipeline-dependency-approval-note-2026-05-09.md
pdf-structured-data-pipeline-wheelhouse-runbook-2026-05-09.md
pdf-structured-data-pipeline-poc-checklist-2026-05-09.md
```

## どれを読めばいいか

| 目的 | 読むもの |
|---|---|
| 全体を知りたい | このREADME |
| 設計意図を知りたい | `pdf-structured-data-pipeline-design-2026-05-09.md` |
| 実行したい | `pdf-structured-data-pipeline-runbook-2026-05-09.md` |
| 社内申請したい | `pdf-structured-data-pipeline-dependency-approval-note-2026-05-09.md` |
| wheelhouseを作りたい | `pdf-structured-data-pipeline-wheelhouse-runbook-2026-05-09.md` |
| 実PDFでPoCしたい | `pdf-structured-data-pipeline-poc-checklist-2026-05-09.md` |

## 現在のPoC結果

公開PDF 3件で検証済み。

| sample | pages | blocks | words | tables | images | validation |
|---|---:|---:|---:|---:|---:|---|
| Japanese sample test | 5 | 133 | 213 | 0 | 0 | ok |
| text and table sample | 2 | 25 | 101 | 1 | 0 | ok |
| with images sample | 3 | 15 | 153 | 1 | 1 | ok |

## 判断基準

Phase 1で十分:

- デジタルPDF中心。
- 主要本文・見出しが取れる。
- 表は最低限検出できる。
- warningで失敗分類できる。
- LLMで業務JSON化できる。

Phase 1.5 / Phase 2検討:

- ページ画像化が必要 → `pypdfium2`
- スキャンPDFが多い → OCR系
- レイアウト・表・読み順が厳しい → Docling / MinerU
