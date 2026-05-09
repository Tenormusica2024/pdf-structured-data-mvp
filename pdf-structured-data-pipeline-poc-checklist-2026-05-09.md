---
title_ja: "社内PDF構造化 PoCチェックリスト v0.1"
aliases:
  - "PDF構造化PoCチェックリスト"
  - "PDF structuring PoC checklist"
summary_ja: "社内ルール系PDF 3〜5本でPDF構造化MVPの実用性を評価するためのサンプル選定、実行、評価、拡張判断チェックリスト。"
tags:
  - "topic/document-processing"
  - "topic/pdf-extraction"
  - "topic/poc"
  - "project/curiosity-wiki"
  - "status/draft"
  - "source/conversation"
project_links:
  - "curiosity-wiki"
doc_kind: "チェックリスト"
freshness_hint: "current"
created: "2026-05-09"
updated: "2026-05-09"
normalization_state: "draft"
---
# 社内PDF構造化 PoCチェックリスト v0.1

## 目的

社内ルール系PDF 3〜5本を使い、Phase 1構成で実用可能かを確認する。  
無理に高精度化せず、崩れ方を分類して、pypdfium2 / Docling / OCR系を申請する必要があるか判断する。

## 1. サンプル選定

最低3本、可能なら5本選ぶ。

| 種類 | 目的 | 選定 |
|---|---|---|
| シンプルなルール文書 | 基本文字抽出確認 | 1本 |
| 章・節・条項がある文書 | 階層化確認 | 1本 |
| 表・改定履歴がある文書 | table抽出確認 | 1本 |
| 図・フロー・画像がある文書 | image抽出確認 | 任意 |
| 古いPDF/スキャン疑い | 失敗分類確認 | 任意 |

注意:

- NDA/機密の扱いに注意。
- 外部LLM/APIへPDF本文を出さない。
- サンプルPDFそのものをGitに入れない。

## 2. 実行コマンド

各PDFで実行する。

```powershell
python .\scripts\run_pdf_struct_pipeline.py path\to\input.pdf `
  --out .\outputs\pdf-structured-poc `
  --extract-images `
  --compact-prompt `
  --draft-business
```

出力:

```text
outputs/pdf-structured-poc/{pdf_basename}/
```

## 3. 自動検証

```powershell
python .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured-poc\{pdf_basename} --json
```

必須:

- `ok=true`
- `errors=0`
- `business_checked=true` ※ `--draft-business` 使用時

## 4. 手動確認項目

### 4.1 intermediate.json

- `pages` 数がPDFと一致している。
- 主要本文が `text_blocks` に入っている。
- 見出しらしい行が `heading_candidate` になっている。
- ページごとに `warnings` が妥当。
- 表があるページで `tables` が出ている。
- 画像があるページで `images` またはwarningが出ている。

### 4.2 business_input.json

- LLMへ渡すには大きすぎない。
- block idが残っている。
- tables/images/warningsが落ちていない。

### 4.3 business_prompt.md

- 社内LLMへ貼れるサイズ。
- 機密情報の扱いが社内規定に合う。
- `source_page` / `source_block_ids` 必須指示が入っている。

### 4.4 business.json

`draft_pdf_business_json.py` の出力は品質評価用ではなく、source参照チェック用。  
LLM生成版を作る場合は以下を見る。

- sectionsが章・節・条項に近い。
- rules/procedures/definitionsに実用的に分類されている。
- 各要素の `source_page` / `source_block_ids` が正しい。
- 原文にない推測が入っていない。

## 5. 評価表

各PDFについて記録する。

| PDF | pages | blocks | tables | images | warnings | 自動検証 | 手動評価 | 備考 |
|---|---:|---:|---:|---:|---|---|---|---|
| sample1.pdf |  |  |  |  |  |  |  |  |
| sample2.pdf |  |  |  |  |  |  |  |  |
| sample3.pdf |  |  |  |  |  |  |  |  |

## 6. 合格ライン

Phase 1を継続する条件:

- シンプル文書の主要本文がほぼ取れる。
- 章・節・条項の候補が概ね残る。
- 業務JSON要素にsource参照を付けられる。
- 表が完全でなくても、失敗warningで検出できる。
- 画像が完全でなくても、必要性を分類できる。

## 7. 拡張判断

### pypdfium2を検討

- ページ全体PNGが必要。
- PDF内の図・フローをAIエージェントに読ませたい。
- 埋め込み画像抽出だけでは不足。

### OCR系を検討

- `possible_scanned_page` が多い。
- `no_text_layer_detected` が多い。
- 画像PDFが主対象だった。

### Docling / MinerUを検討

- デジタルPDFだが、レイアウト階層・表・読み順が崩れすぎる。
- Phase 1のrule-based整形では限界。

### Phase 1で十分

- 主要本文・見出し・表の最低限が取れる。
- LLM階層化で業務JSONとして使える。
- source traceが維持できる。

## 8. 失敗を成果にする観点

PoCの目的は、全PDFを完璧に変換することではない。  
以下を分類できれば成果。

- デジタルPDFで普通に処理できる群。
- 表だけ怪しい群。
- 画像/図が必要な群。
- スキャン/OCRが必要な群。
- ライセンス・依存追加申請が必要な群。

## 9. 関連

- 設計: `pdf-structured-data-pipeline-design-2026-05-09.md`
- 運用手順: `pdf-structured-data-pipeline-runbook-2026-05-09.md`
- wheelhouse手順: `pdf-structured-data-pipeline-wheelhouse-runbook-2026-05-09.md`
