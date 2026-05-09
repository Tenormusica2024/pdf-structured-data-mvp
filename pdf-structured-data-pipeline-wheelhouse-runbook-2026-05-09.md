---
title_ja: "PDF構造化MVP wheelhouse作成手順 v0.1"
aliases:
  - "PDF構造化 wheelhouse"
  - "pdf structurizer wheelhouse runbook"
summary_ja: "社内PCで直接PyPIへアクセスしない前提で、PDF構造化MVPに必要なPython wheelを別環境で収集し、承認・持ち込み・オフライン導入するための手順。"
tags:
  - "topic/dependency-approval"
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
# PDF構造化MVP wheelhouse作成手順 v0.1

## 目的

社内PCで直接PyPIへアクセスしない前提で、PDF構造化MVPに必要なPython packageをwheelhouseとして事前収集し、社内チェック・承認後に導入する。

## 対象package

最小対象:

```text
pdfplumber
pdfminer.six
pypdf
pypdfium2
Pillow
```

注意:

- `pdfplumber` は `pdfminer.six` などに依存する。
- PoC確認時点では `pdfplumber 0.11.9` が `pypdfium2` に依存していたため、wheelhouse対象に含める。
- `Pillow` は画像処理系の依存として入る場合がある。
- バージョンはPoC時点で固定する。固定しないと後日再現性が落ちる。

## 1. 承認前に用意するファイル

### requirementsファイル

実ファイル:

```text
requirements-pdf-structurizer.txt
```

例:

```text
pdfplumber==0.11.9
pdfminer.six==20251230
pypdf==6.10.2
pypdfium2==5.8.0
Pillow
```

PoCで確認したバージョン:

```text
pdfplumber 0.11.9
pdfminer.six 20251230
pypdf 6.10.2
```

`Pillow` は環境解決に任せるか、承認時に実際に解決されたバージョンへ固定する。

## 2. wheelhouseを作成する

インターネット接続可能な検証用Python環境で実行する。

```powershell
mkdir wheelhouse
python -m pip download -r requirements-pdf-structurizer.txt -d wheelhouse
```

Windows社内PCと同じPythonバージョン・同じOS/CPUに近い環境で作るのが望ましい。

## 3. wheel一覧を出す

```powershell
Get-ChildItem .\wheelhouse | Select-Object Name,Length | Format-Table -AutoSize
```

承認用に `wheelhouse-manifest.txt` を作る。

```powershell
Get-ChildItem .\wheelhouse | ForEach-Object {
  \"{0}`t{1}\" -f $_.Name, $_.Length
} | Set-Content .\wheelhouse-manifest.txt -Encoding utf8
```

## 4. ハッシュを出す

```powershell
Get-ChildItem .\wheelhouse | ForEach-Object {
  $hash = Get-FileHash $_.FullName -Algorithm SHA256
  \"{0}`t{1}\" -f $_.Name, $hash.Hash
} | Set-Content .\wheelhouse-sha256.txt -Encoding utf8
```

社内チェック用には以下をまとめる。

```text
requirements-pdf-structurizer.txt
wheelhouse-manifest.txt
wheelhouse-sha256.txt
wheelhouse/
```

## 5. オフライン導入

社内PC側で、承認済みwheelhouseを配置した後に実行する。

```powershell
python -m venv .venv-pdf-structurizer
.\.venv-pdf-structurizer\Scripts\python.exe -m pip install --no-index --find-links .\wheelhouse -r .\requirements-pdf-structurizer.txt
```

## 6. 依存確認

```powershell
.\.venv-pdf-structurizer\Scripts\python.exe .\scripts\pdf_structurizer.py --check-deps
```

期待:

```json
{
  "dependencies": [
    { "package": "pdfplumber", "available": true },
    { "package": "pdfminer.six", "available": true },
    { "package": "pypdf", "available": true }
  ]
}
```

## 7. smoke test

公開サンプルではなく、社内で許可されたテストPDFを使う。

```powershell
.\.venv-pdf-structurizer\Scripts\python.exe .\scripts\run_pdf_struct_pipeline.py path\to\sample.pdf `
  --out .\outputs\pdf-structured `
  --extract-images `
  --compact-prompt `
  --draft-business
```

検証:

```powershell
.\.venv-pdf-structurizer\Scripts\python.exe .\scripts\validate_pdf_structured_outputs.py --dir .\outputs\pdf-structured\{pdf_basename} --json
```

## 8. NG/保留条件

以下が出たら、Phase 1だけで無理に進めない。

- wheelhouse内に想定外の巨大ファイルが含まれる。
- セキュリティチェックでPillow等のバイナリwheelが保留になる。
- `--check-deps` は通るがPDF処理でImportErrorが出る。
- 社内PDFの多くが `possible_scanned_page` になる。

## 9. pypdfium2の扱い

PoC時点の `pdfplumber` は `pypdfium2` を依存に含むため、package導入自体はPhase 1の依存に含める。

ただし、以下の用途で `pypdfium2` を直接使う実装はPhase 1.5として別判断にする。

- ページ全体PNG化が必要。
- PDF内画像抽出が不安定。
- 図表・フローチャートをAIエージェントへ視覚入力したい。
- 社内PDFに画像中心ページが多い。

ただし `pypdfium2` はネイティブバイナリ同梱wheelの可能性があるため、Phase 1とは別申請にする。

## 10. 関連

- 設計: `pdf-structured-data-pipeline-design-2026-05-09.md`
- 運用手順: `pdf-structured-data-pipeline-runbook-2026-05-09.md`
- 依存申請メモ: `pdf-structured-data-pipeline-dependency-approval-note-2026-05-09.md`
