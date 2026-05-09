---
title_ja: "社内PDF構造化パイプライン運用手順 v0.1"
aliases:
  - "PDF構造化運用手順"
  - "PDF structurizer runbook"
summary_ja: "Windows社内PCでPDF構造化MVPを実行するための依存確認、実行、検証、出力確認、トラブル分類の短い手順。"
tags:
  - "topic/document-processing"
  - "topic/pdf-extraction"
  - "topic/runbook"
  - "project/curiosity-wiki"
  - "status/draft"
  - "source/conversation"
project_links:
  - "curiosity-wiki"
doc_kind: "運用手順"
freshness_hint: "current"
created: "2026-05-09"
updated: "2026-05-09"
normalization_state: "draft"
---
# 社内PDF構造化パイプライン運用手順 v0.1

## 目的

Windows社内PC上で、社内ルール系PDFを以下へ変換する。

- `intermediate.json`: PDFから抽出したページ・テキスト・表・画像・bbox・warning。
- `business_input.json`: LLMへ渡しやすい圧縮入力。
- `business_prompt.md`: 業務JSON生成用プロンプト。
- `business.json`: LLMまたは簡易ドラフトによる業務JSON。
- `pipeline_summary.json`: 実行結果サマリ。

## 前提

- 外部SaaS/APIは使わない。
- モデルDLはしない。
- exe導入はしない。
- 社内で許可されたPython環境または承認済みwheelhouseを使う。
- `draft_pdf_business_json.py` は検証用の簡易ドラフトであり、最終品質の業務抽出ではない。

## 1. 依存確認

```powershell
python .\scripts\pdf_structurizer.py --check-deps
```

期待:

```text
pdfplumber: available true
pdfminer.six: available true
pypdf: available true
```

未導入の場合は、依存申請メモ `pdf-structured-data-pipeline-dependency-approval-note-2026-05-09.md` を使う。

## 2. 1PDFを処理する

```powershell
python .\scripts\run_pdf_struct_pipeline.py path\to\input.pdf `
  --out .\outputs\pdf-structured `
  --extract-images `
  --compact-prompt `
  --draft-business
```

`--draft-business` はsource参照検証用。LLMで本番品質の `business.json` を作る場合は、生成された `business_prompt.md` を使う。

## 3. 出力を確認する

```text
outputs/pdf-structured/{pdf_basename}/
  intermediate.json
  business_input.json
  business_prompt.md
  business.json              # --draft-business指定時
  extraction_report.json
  pipeline_summary.json
  images/
  logs/run.log
```

## 4. 検証する

```powershell
python .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured\{pdf_basename} --json
```

見る項目:

- `ok`: `true` なら構造上は通過。
- `business_checked`: `true` なら `business.json` も検証済み。
- `counts.errors`: 0が必須。
- `counts.warnings`: 0が望ましいが、抽出品質warningは内容確認で許容する場合あり。

## 5. warningの読み方

| warning | 意味 | 対応 |
|---|---|---|
| `no_text_layer_detected` | テキスト層なし | スキャンPDFの可能性。Phase 1では対象外 |
| `possible_scanned_page` | 画像PDFの疑い | OCR系拡張候補 |
| `low_text_density` | テキストが極端に少ない | 画像/図中心ページの可能性 |
| `table_mostly_empty` | 空テーブル誤検出の可能性 | tableを使わずtext_blocks中心に処理 |
| `table_high_empty_cell_ratio` | 表抽出品質が低い | 手動確認または表抽出改善 |
| `image_metadata_found_but_save_failed` | 画像メタはあるが保存失敗 | pypdfium2等のPhase 1.5検討 |

## 6. LLMで業務JSONを作る場合

1. `business_prompt.md` を社内Codex/LLMへ渡す。
2. JSONのみを出力させる。
3. 出力を `{output_dir}/business.json` として保存。
4. 検証する。

```powershell
python .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured\{pdf_basename} --json
```

重要:

- 各要素に `source_page` と `source_block_ids` が必要。
- `source_block_ids` は `intermediate.json` に存在するIDだけを使う。
- 推測補完は禁止。

## 7. 失敗時の切り分け

### 依存がない

`--check-deps` で不足packageを確認し、承認済み手順で導入する。

### テキストが取れない

`warnings` に `no_text_layer_detected` / `possible_scanned_page` がある場合、スキャンPDFの可能性が高い。Phase 1では無理に対応しない。

### 表が崩れる

`table_mostly_empty` / `table_high_empty_cell_ratio` がある場合、表を信頼せず、text blockや原文確認を優先する。

### 画像が取れない

`images/` が空でも、ページ内に図がある場合はページレンダリングが必要。pypdfium2をPhase 1.5候補にする。

## 8. 推奨PoC手順

1. 社内ルールPDFを3〜5本選ぶ。
2. それぞれ統合パイプラインを実行する。
3. `pipeline_summary.json` と `extraction_report.json` を比較する。
4. warningの多いPDFを分類する。
5. pypdfium2 / Docling / OCR系の申請要否を判断する。

## 9. 関連

- 入口README: `pdf-structured-data-pipeline-readme-2026-05-09.md`
- 設計: `pdf-structured-data-pipeline-design-2026-05-09.md`
- 依存申請メモ: `pdf-structured-data-pipeline-dependency-approval-note-2026-05-09.md`
- wheelhouse作成手順: `pdf-structured-data-pipeline-wheelhouse-runbook-2026-05-09.md`
- PoCチェックリスト: `pdf-structured-data-pipeline-poc-checklist-2026-05-09.md`
- 業務JSONプロンプト: `prompts/pdf_business_json_prompt_template.md`
