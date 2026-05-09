---
title_ja: "PDF構造化MVP 依存申請メモ v0.1"
aliases:
  - "PDF構造化依存申請"
  - "pdf structurizer dependency approval"
summary_ja: "Windows社内PCでPDF構造化MVPを動かすために必要なPython package、用途、外部通信・exe・モデルDLの有無、初期リスク評価をまとめた申請用メモ。"
tags:
  - "topic/document-processing"
  - "topic/dependency-approval"
  - "topic/pdf-extraction"
  - "project/curiosity-wiki"
  - "status/draft"
  - "source/conversation"
project_links:
  - "curiosity-wiki"
doc_kind: "申請メモ"
freshness_hint: "current"
created: "2026-05-09"
updated: "2026-05-09"
normalization_state: "draft"
---
# PDF構造化MVP 依存申請メモ v0.1

## 目的

Windows社内PC上で、社内ルール系PDFを中間構造JSON・業務JSONへ変換するMVPを検証する。

このMVPでは、外部SaaS/API、有料ツール、アカウント登録必須ツール、モデルDL、exe導入を初手では使わない。

## 申請対象package

| package | 用途 | 初期リスク評価 |
|---|---|---|
| `pdfplumber` | PDFページからテキスト、word bbox、table、image metadataを抽出 | 低〜中 |
| `pdfminer.six` | `pdfplumber` のPDFテキスト解析基盤 | 低 |
| `pypdf` | PDF metadata、page count、埋め込み画像抽出補助 | 低 |
| `pypdfium2` | `pdfplumber` の依存。PDFiumネイティブwheelを含む可能性 | 中 |
| `Pillow` | 画像保存・画像処理補助。`pdfplumber` 経由で入る場合あり | 低〜中 |

## 非対象

初手では以下を申請しない。

| ツール | 後回し理由 |
|---|---|
| `pypdfium2` のページレンダリング直接利用 | package自体はpdfplumber依存で入る可能性あり。ページPNG化などの直接利用はPhase 1.5 |
| Docling | PyTorch/モデルDL/依存が重い可能性 |
| PaddleOCR / PP-StructureV3 | モデルDL・Windows運用が重い |
| MinerU | モデルDL・依存・ライセンス確認が必要 |
| Marker | GPL-3.0懸念 |
| Camelot / tabula | Ghostscript/Java等の依存が出やすい |
| OCRmyPDF / Tesseract | exe導入が必要になりやすい |
| PyMuPDF | AGPL/商用ライセンス懸念 |

## 外部通信

実行時の外部通信は不要。

ただし、package導入時にPyPI等へアクセスする場合がある。社内規定上、直接PyPIアクセスが難しい場合は以下を想定する。

- 承認済みwheelhouseから導入。
- 社内PyPI mirrorから導入。
- セキュリティ確認済みartifactを配布。

## exe導入

不要。

このMVPはPython packageのみで動かす方針。Ghostscript、Java、Tesseract、Poppler等の外部実行ファイルは初手では使わない。

## モデルDL

不要。

OCRモデル、レイアウト解析モデル、LLMモデルのDLは初手では行わない。

## アカウント登録・有料API

不要。

LlamaCloud、Datalab API、Mistral OCR、Azure Document Intelligence、AWS Textract、Google Document AI、Adobe PDF Extract API等は使わない。

## LLM利用について

社内で許可済みのCodex/LLM環境がある場合のみ、`business_prompt.md` から `business.json` を生成する。  
PDF抽出ツール側は外部LLM/APIに依存しない。

## 期待する出力

```text
intermediate.json
business_input.json
business_prompt.md
business.json
extraction_report.json
pipeline_summary.json
images/
logs/run.log
```

## 検証方法

依存確認:

```powershell
python .\scripts\pdf_structurizer.py --check-deps
```

統合実行:

```powershell
python .\scripts\run_pdf_struct_pipeline.py path\to\input.pdf `
  --out .\outputs\pdf-structured `
  --extract-images `
  --compact-prompt `
  --draft-business
```

検証:

```powershell
python .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured\{pdf_basename} --json
```

## 既存PoC結果

2026-05-09時点で公開PDFサンプル3件をテスト。

| sample | pages | blocks | words | tables | images | validation |
|---|---:|---:|---:|---:|---:|---|
| UC Berkeley Japanese sample test | 5 | 133 | 213 | 0 | 0 | ok |
| text and table sample | 2 | 25 | 101 | 1 | 0 | ok |
| with images sample | 3 | 15 | 153 | 1 | 1 | ok |

## 注意点

- スキャンPDFはPhase 1では基本対応不可。
- 複雑な表は崩れる場合がある。
- PDF内画像抽出はPDF構造に依存し、不完全な場合がある。
- 画像ページ全体のPNG化が必要になった場合、`pypdfium2` をPhase 1.5として別途申請する。

## 関連

- 設計: `pdf-structured-data-pipeline-design-2026-05-09.md`
- 運用手順: `pdf-structured-data-pipeline-runbook-2026-05-09.md`
- wheelhouse作成手順: `pdf-structured-data-pipeline-wheelhouse-runbook-2026-05-09.md`
- PoCチェックリスト: `pdf-structured-data-pipeline-poc-checklist-2026-05-09.md`
