---
title_ja: "社内PDF構造化パイプライン設計 v0.1"
aliases:
  - "PDF structured data pipeline"
  - "PDF構造化MVP"
  - "PDF to intermediate JSON"
summary_ja: "Windows社内PC制約下で、外部SaaS/API・有料ツール・アカウント登録・モデルDL・exe導入を初手で避けつつ、社内ルール系PDFを中間構造JSONと業務JSONへ段階的に変換するための設計。"
tags:
  - "topic/document-processing"
  - "topic/pdf-extraction"
  - "topic/knowledge-operations"
  - "topic/automation-reliability"
  - "project/curiosity-wiki"
  - "status/draft"
  - "source/conversation"
project_links:
  - "curiosity-wiki"
  - "vault-d"
interest_signals:
  - "knowledge-management"
  - "agent-operations"
  - "automation-reliability"
doc_kind: "設計書"
freshness_hint: "current"
created: "2026-05-09"
updated: "2026-05-09"
normalization_state: "draft"
normalization_notes: "Codex調査とGrok4レビューを反映した初期設計。実装・PoC結果に応じて更新する。"
---
# 社内PDF構造化パイプライン設計 v0.1

**作成日**: 2026-05-09  
**対象環境**: Windows 社内PC  
**主対象**: 日本語を含む社内ルール系PDF  
**基本方針**: 低リスクMVPから開始し、崩れるPDFだけ段階的に強化する

## 1. 目的

社内ルール系PDFを対象に、外部SaaS/API・有料ツール・アカウント登録・モデルDL・exe導入を初手で前提にせず、Windows社内PC上でPDF情報を構造化する。

最終的に以下2種類のデータを生成する。

1. **中間構造JSON**  
   PDFのページ、テキスト、表、画像、bbox、抽出警告を保持する低レイヤーJSON。

2. **業務JSON**  
   社内ルール文書として、章・節・条項・ルール・手順・例外・定義などに階層化したJSON。

## 2. 前提条件

- OSはWindows。
- 有料版ツール、アカウント登録必須ツール、外部SaaS/API前提ツールは初手では使わない。
- 追加ツール側が外部通信・モデルDLを前提にする構成は初手では避ける。
- exeファイルのDL/導入は基本制限され、許可が必要。
- モデルDLも基本NG。許可は取れる可能性があるが、DL前チェックが必要なため後回しにする。
- 社内環境でCodex等のLLMは利用可能。抽出後のJSON階層化・業務スキーマ化にLLMを使うことは許容。
- PDFは日本語を含む。
- 現時点の主対象は社内ルール系ドキュメント。
- PDF内の画像も、社内AIエージェントが読み込める形で保存できるとよい。
- ライセンスは現時点では未確定。GPL/AGPLなどの懸念が強いものは初手では避ける。

## 3. 採用方針

### Phase 1: 低リスクMVP

初手は以下を中心にする。

```text
pdfplumber
pdfminer.six
pypdf
Pillow
```

理由:

- pip導入のみで始めやすい。
- exe導入不要。
- モデルDL不要。
- 外部API不要。
- アカウント登録不要。
- Windowsで比較的動かしやすい。
- 日本語デジタルPDFに対応できる可能性が高い。
- ライセンスリスクが比較的低い。

この段階では、**デジタルPDF中心**で検証する。スキャンPDFは失敗を検知して分類する対象とし、初手では完全対応を狙わない。

### Phase 1.5: 画像・ページレンダリング強化

候補:

```text
pypdfium2
```

用途:

- PDFページ全体のPNG化。
- 埋め込み画像抽出の補強。
- 図表・フローチャート・画像付きページをAIエージェントに読ませる。

注意:

- exeではないが、Python wheelにPDFiumのネイティブバイナリを含む可能性がある。
- 社内審査上はPhase 1よりリスクが高い。
- Docling / PaddleOCR / MinerUよりは軽い候補として扱う。

導入判断:

```text
Phase 1で画像抽出・視覚情報が不足した場合のみ、Phase 1.5として追加申請候補にする。
```

### Phase 2以降: 高精度化候補

| ツール | 用途 | 初手で避ける理由 |
|---|---|---|
| Docling | 高精度PDF構造化 | PyTorch/モデルDL/依存が重い可能性 |
| PaddleOCR / PP-StructureV3 | OCR・スキャンPDF・複雑表 | モデルDL・Paddle依存・Windows運用が重い |
| MinerU | 高精度Markdown/JSON化 | モデルDL・依存・追加ライセンス条項確認が必要 |
| Marker | PDF→Markdown/JSON | GPL-3.0懸念、Structured ExtractionはLLM service前提 |
| Camelot / tabula | 表抽出 | Ghostscript/Java等の依存が出やすい |
| OCRmyPDF / Tesseract | OCR | exe導入が必要になりやすい |
| PyMuPDF | 高速PDF処理 | AGPL/商用ライセンス懸念 |

## 4. 全体アーキテクチャ

```text
PDF
 ↓
[Extraction Layer]
 pdfplumber / pdfminer.six / pypdf
 ↓
中間構造JSON + images/
 ↓
[Structuring Layer]
 社内Codex/LLM
 ↓
業務JSON
 ↓
[Validation Layer]
 jsonschema / Pydantic / source参照チェック
 ↓
保存・検索・社内AIエージェント利用
```

## 5. 出力ディレクトリ構成

```text
output/
  {pdf_basename}/
    intermediate.json
    business_input.json
    business.json
    extraction_report.json
    images/
      p001_img001.png
      p002_img001.png
    pages/
      p001.png        # Phase 1.5以降
    logs/
      run.log
```

## 6. 中間構造JSONスキーマ案

```json
{
  "source_file": "example.pdf",
  "source_hash": "sha256...",
  "parser": {
    "name": "pdfplumber",
    "version": "..."
  },
  "pages": [
    {
      "page": 1,
      "width": 595,
      "height": 842,
      "text_blocks": [
        {
          "id": "p1-b1",
          "text": "第1章 総則",
          "bbox": [50, 80, 300, 100],
          "block_type": "heading_candidate"
        }
      ],
      "words": [],
      "tables": [
        {
          "id": "p1-t1",
          "bbox": [40, 200, 550, 400],
          "cells": []
        }
      ],
      "images": [
        {
          "id": "p1-img1",
          "path": "images/p001_img001.png",
          "bbox": [100, 300, 400, 500]
        }
      ],
      "warnings": []
    }
  ]
}
```

### 6.1 warnings方針

`warnings` は後続のルーティングに使うため、必ず残す。

例:

```json
[
  "no_text_layer_detected",
  "possible_scanned_page",
  "table_extraction_failed",
  "image_extraction_failed",
  "vertical_text_suspected",
  "multi_column_layout_suspected"
]
```

目的:

- Docling / PaddleOCR / MinerUなどへの拡張要否を判断する。
- PDFごとの崩れ方を分類する。
- 人間確認が必要な箇所を絞る。

## 7. 業務JSONスキーマ案

```json
{
  "document_title": "...",
  "version": "...",
  "sections": [
    {
      "number": "1",
      "title": "総則",
      "body": "...",
      "children": [],
      "source_page": 1,
      "source_block_ids": ["p1-b1", "p1-b2"]
    }
  ],
  "rules": [
    {
      "type": "prohibition",
      "text": "...",
      "source_page": 3,
      "source_block_ids": ["p3-b12"]
    }
  ],
  "definitions": [],
  "procedures": [],
  "exceptions": [],
  "revision_history": []
}
```

必須方針:

```text
業務JSONの各要素には source_page / source_block_ids を必ず残す。
```

これにより、LLMによる階層化後も原文追跡できる。

## 8. CLI仕様案

基本コマンド:

```powershell
python pdf_structurizer.py input.pdf --out output/
```

オプション案:

```text
--extract-images       埋め込み画像を保存
--no-tables            表抽出を無効化
--debug                詳細ログ出力
--pages 1-5            対象ページ指定
--business-json        Codex用入力JSONも生成
--fail-on-warning      warning発生時に非ゼロ終了する検証用オプション
```

検証コマンド:

```powershell
python .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured-test\text_and_table --json
```

## 9. 評価指標

3〜5本の社内PDFで以下を見る。

| 項目 | 評価内容 | 目標 |
|---|---|---|
| テキスト抽出 | 主要本文が欠落しないか | 主要本文の欠落なし |
| 日本語品質 | 文字化け、改行崩れ、結合ミス | 手動確認で実用範囲 |
| 見出し検出 | 章・節・条項を拾えるか | heading_candidateとして概ね拾える |
| 表抽出 | 表が検出できるか、失敗を記録できるか | 完全でなくても失敗記録可能 |
| 画像抽出 | 画像path/bboxを記録できるか | 画像ありページでpath/bboxを残す |
| トレーサビリティ | 業務JSON要素にsource参照があるか | source参照100% |
| LLM階層化 | 社内ルール文書として使えるJSONになるか | section/rule/procedure化できる |
| 失敗分類 | スキャンPDF/画像PDF/複雑表を判定できるか | warningsで分類可能 |
| パフォーマンス | 1PDFあたり処理時間・メモリ | PoCで許容範囲を測る |

## 10. 既知リスク

- スキャンPDFはPhase 1では基本対応不可。
- 縦書き・ルビ・多段組で崩れる可能性がある。
- 罫線なし表、結合セル、複雑表は失敗しやすい。
- PDF内画像抽出はPDF構造次第で不完全になる可能性がある。
- pypdfium2は便利だが、ネイティブバイナリ同梱wheelの審査リスクがある。
- GPL/AGPLコードの部分流用は避ける。コードコピーではなく、設計思想の参考に留める。

## 11. GPL/AGPLコード参照方針

安全寄り:

- 実装思想を読む。
- 仕様やテスト観点を参考にする。
- 自前で再実装する。
- MIT/BSD/Apache系の依存だけを採用する。

避ける:

- GPL/AGPLコードを関数単位でコピーする。
- 変数名や構造だけ変えて移植する。
- 社内ツールだから大丈夫と判断して派生義務を無視する。

## 12. 次の実装ステップ

1. `pdf_structurizer.py` の最小CLIを作る。 **完了: `scripts/pdf_structurizer.py`**
2. 1PDFで `intermediate.json` を生成する。
3. text block / word / table / image metadata を出力する。
4. 埋め込み画像保存を追加する。
5. 3〜5本のPDFで評価する。
6. Codex用 `business_input.json` を整形する。
7. 業務JSON生成プロンプトを固定化する。
8. 崩れるPDFを分類し、pypdfium2 / Docling / PaddleOCR の申請要否を判断する。

## 13. 実装時の最小成功条件

MVP完了条件:

- `intermediate.json` が出る。
- ページごとにtext blockまたはwarningが残る。
- 画像がある場合、可能な範囲で `images/` に保存され、JSONにpath/bboxが残る。
- 業務JSON変換用の `business_input.json` が出る。
- 業務JSONの各要素にsource参照を付けられる。
- 失敗PDFをwarningで分類できる。

## 14. 更新方針

- PoC結果を反映して、Phase 1の実用性を評価する。
- 画像・ページレンダリングが必要になった時点でpypdfium2申請判断を行う。
- スキャンPDFや複雑表の比率が高い場合のみ、Docling / PaddleOCR / MinerUを再評価する。
- ライセンス確認結果はこの文書に追記する。

## 14.1 関連運用文書

- 運用手順: `pdf-structured-data-pipeline-runbook-2026-05-09.md`
- 依存申請メモ: `pdf-structured-data-pipeline-dependency-approval-note-2026-05-09.md`
- wheelhouse作成手順: `pdf-structured-data-pipeline-wheelhouse-runbook-2026-05-09.md`
- PoCチェックリスト: `pdf-structured-data-pipeline-poc-checklist-2026-05-09.md`
- 入口README: `pdf-structured-data-pipeline-readme-2026-05-09.md`
- requirements: `requirements-pdf-structurizer.txt`

## 15. 実装メモ

初期CLI:

```text
scripts/pdf_structurizer.py
```

スキーマ:

```text
schemas/pdf_intermediate_schema.json
schemas/pdf_business_schema.json
```

検証CLI:

```text
scripts/validate_pdf_structured_outputs.py
```

プロンプト生成CLI:

```text
scripts/build_pdf_business_prompt.py
```

検証用ドラフト生成CLI:

```text
scripts/draft_pdf_business_json.py
```

統合パイプラインCLI:

```text
scripts/run_pdf_struct_pipeline.py
```

業務JSON生成プロンプト:

```text
prompts/pdf_business_json_prompt_template.md
```

依存確認:

```powershell
python .\scripts\pdf_structurizer.py --check-deps
```

基本実行:

```powershell
python .\scripts\pdf_structurizer.py path\to\input.pdf --out .\outputs\pdf-structured --extract-images --business-json
```

2026-05-09時点のローカル確認:

- `python -m py_compile scripts/pdf_structurizer.py`: 成功。
- `--check-deps`: `pypdf 5.9.0` は利用可能。`pdfplumber` と `pdfminer.six` は未導入。
- 依存導入は社内承認後、承認済みwheelhouse等から行う想定。

2026-05-09 テスト実行:

- 公開PDFサンプル: UC Berkeley Japanese `J100A sample test (1).pdf`
- テスト用一時venv: `%LOCALAPPDATA%\Temp\pdf_struct_test_venv`
- 依存: `pdfplumber 0.11.9`, `pdfminer.six 20251230`, `pypdf 6.10.2`
- 出力先: `outputs/pdf-structured-test/J100A_sample_test/`
- 結果:
  - `intermediate.json`: 100,439 bytes
  - `business_input.json`: 40,338 bytes
  - `extraction_report.json`: 388 bytes
  - processed pages: 5
  - warning counts: `{}`
  - tables/images: このサンプルでは検出なし
- 実装改善:
  - `--debug` 時に `pdfminer` / `pypdf` 内部ログが大量出力されないよう、依存ライブラリloggerをWARNINGに固定。

2026-05-09 追加テスト:

- 表あり公開PDF: `https://api.slingacademy.com/v1/sample-data/files/text-and-table.pdf`
  - 保存先: `outputs/pdf-structured-samples/text_and_table.pdf`
  - 出力先: `outputs/pdf-structured-test/text_and_table/`
  - 結果:
    - page count: 2
    - page 1: table 1件検出
    - table rows: 17
    - table quality: `non_empty_cell_count=51`, `empty_cell_ratio=0.0`
    - warning counts: `{}`
- 画像あり公開PDF: `https://13dagger.github.io/pdf-test-files/with-images.pdf`
  - 保存先: `outputs/pdf-structured-samples/with_images.pdf`
  - 出力先: `outputs/pdf-structured-test/with_images/`
  - 結果:
    - page count: 3
    - page 3: image 1件抽出、`images/p003_img001.png` 保存
    - page 2: pdfplumberが空テーブルを1件誤検出
    - warning counts: `{ "p2-t1:table_mostly_empty": 1 }`
- 実装改善:
  - table quality metadataを追加: `row_count`, `total_cell_count`, `non_empty_cell_count`, `empty_cell_ratio`
  - 抽出セルが空に近い表へ `table_mostly_empty` / `table_high_empty_cell_ratio` warningを付与
  - `PIL` loggerもWARNING固定

2026-05-09 検証基盤追加:

- `schemas/pdf_intermediate_schema.json` を追加。
- `schemas/pdf_business_schema.json` を追加。
- `scripts/validate_pdf_structured_outputs.py` を追加。
  - `intermediate.json` の基本構造、ID重複、bbox形式、page/id整合性を検査。
  - `business.json` が存在する場合、`source_page` / `source_block_ids` の存在と中間JSONへの参照整合性を検査。
- `prompts/pdf_business_json_prompt_template.md` を追加。
  - `business_input.json` から業務JSONを生成するためのLLM向けテンプレート。
  - 原文追跡と推測禁止を明記。

2026-05-09 業務JSON導線追加:

- `scripts/build_pdf_business_prompt.py` を追加。
  - `business_input.json` と `prompts/pdf_business_json_prompt_template.md` から `business_prompt.md` を生成。
  - `--compact` で埋め込みJSONを圧縮可能。
- `scripts/draft_pdf_business_json.py` を追加。
  - LLM品質の代替ではなく、検証CLIのsmoke testとsource参照チェック用の簡易ドラフト生成。
  - heading_candidateをsection化し、source_page / source_block_ids を必ず付与。
- 既存3サンプルで `business_prompt.md` と `business.json` を生成し、検証CLIを実行。
  - `J100A_sample_test`: business_checked=true, errors=0, warnings=0
  - `text_and_table`: business_checked=true, errors=0, warnings=0
  - `with_images`: business_checked=true, errors=0, warnings=0

2026-05-09 統合パイプライン追加:

- `scripts/run_pdf_struct_pipeline.py` を追加。
- 1コマンドで以下を実行する:
  1. `pdf_structurizer.py`
  2. `build_pdf_business_prompt.py`
  3. 任意で `draft_pdf_business_json.py`
  4. `validate_pdf_structured_outputs.py`
  5. `pipeline_summary.json` 出力
- 実行例:

```powershell
python .\scripts\run_pdf_struct_pipeline.py .\outputs\pdf-structured-samples\text_and_table.pdf `
  --out .\outputs\pdf-structured-pipeline-test `
  --extract-images `
  --compact-prompt `
  --draft-business
```

- `text_and_table.pdf` で統合実行済み。
  - exit code: 0
  - validation_ok: true
  - pages: 2
  - blocks: 25
  - words: 101
  - tables: 1
  - images: 0
  - errors: 0
  - warnings: 0
