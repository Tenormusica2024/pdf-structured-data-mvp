---
title_ja: "PDF業務JSON生成プロンプトテンプレート"
summary_ja: "PDF中間構造JSONまたはbusiness_input.jsonを、社内ルール文書向けの業務JSONへ変換するためのプロンプトテンプレート。"
tags:
  - "topic/pdf-extraction"
  - "topic/structured-output"
  - "project/curiosity-wiki"
doc_kind: "プロンプトテンプレート"
freshness_hint: "current"
created: "2026-05-09"
updated: "2026-05-09"
---
# PDF業務JSON生成プロンプトテンプレート

## 目的

入力されたPDF中間構造JSON / `business_input.json` を、社内ルール文書として使いやすい業務JSONへ変換する。

## 指示

あなたは社内ルール文書の構造化アシスタントです。

入力にはPDFから抽出されたページ単位の `text_blocks`, `tables`, `images`, `warnings` が含まれます。  
以下の制約を必ず守って、業務JSONだけを出力してください。

## 必須制約

1. 出力はJSONのみ。Markdown説明やコードフェンスは不要。
2. 各要素には必ず `source_page` と `source_block_ids` を付ける。
3. `source_block_ids` は入力に存在する `text_blocks[].id` だけを使う。
4. 原文にない内容を追加しない。
5. 不明な値は `null` または空配列にする。
6. 表や画像から判断できない内容を推測で補完しない。
7. 複数ブロックを統合した場合、関係するすべてのblock idを `source_block_ids` に入れる。
8. `warnings` があるページの内容は慎重に扱い、必要なら該当itemに `needs_review: true` を付ける。

## 出力スキーマ

```json
{
  "document_title": "string",
  "version": "string or null",
  "sections": [
    {
      "number": "string or null",
      "title": "string",
      "body": "string",
      "children": [],
      "source_page": 1,
      "source_block_ids": ["p1-b1"]
    }
  ],
  "rules": [
    {
      "type": "prohibition | obligation | permission | condition | note | other",
      "text": "string",
      "source_page": 1,
      "source_block_ids": ["p1-b1"]
    }
  ],
  "definitions": [
    {
      "term": "string",
      "text": "string",
      "source_page": 1,
      "source_block_ids": ["p1-b1"]
    }
  ],
  "procedures": [
    {
      "title": "string or null",
      "steps": ["string"],
      "text": "string",
      "source_page": 1,
      "source_block_ids": ["p1-b1"]
    }
  ],
  "exceptions": [
    {
      "text": "string",
      "source_page": 1,
      "source_block_ids": ["p1-b1"]
    }
  ],
  "revision_history": [
    {
      "date": "string or null",
      "version": "string or null",
      "text": "string",
      "source_page": 1,
      "source_block_ids": ["p1-b1"]
    }
  ]
}
```

## 分類ルール

- `sections`: 見出し・章・節・条・項などの階層。
- `rules`: 禁止、義務、許可、条件、注意事項など、実際の行動判断に使う文。
- `definitions`: 用語の定義。
- `procedures`: 手順、申請、承認、報告、確認などのステップ。
- `exceptions`: 例外、ただし書き、特別扱い。
- `revision_history`: 改定日、版、変更履歴。

## 入力

以下に `business_input.json` を貼り付ける。

```json
{{BUSINESS_INPUT_JSON}}
```
