# Delivery checklist template (納品チェックリスト)

Copy this to `docs/deliverables/delivery-checklist.md`. Fill it last. A box is ticked only when the `証跡` column holds a link, a path, or a quoted output from a real run. An item that does not apply is not ticked: it says `対象外` and the fact that makes it so. Keep the Japanese headings and their order.

```md
# {システム名} 納品チェックリスト

| 項目 | 内容 |
| --- | --- |
| 納品日 | {YYYY-MM-DD} |
| 対象コミット | {commit} |
| 納品先の確認者 | {name} |
| 納品者 | {name} |

## 1. 成果物の網羅

| 済 | 成果物 | 場所 | 版 | 証跡・備考 |
| --- | --- | --- | --- | --- |
| [ ] | 基本設計書 | docs/deliverables/basic-design.md | | 承認の記録: {link} |
| [ ] | 詳細設計書 | docs/deliverables/detailed-design.md | | |
| [ ] | 用語集 | GLOSSARY.md | | |
| [ ] | 指標定義 | METRICS.md | | |
| [ ] | 決定記録 | docs/decisions/ | | |
| [ ] | ソースコード（モデル、テスト、マクロ） | {repo, tag} | | |
| [ ] | データカタログ（モデルと列の説明） | `dbt docs generate` の出力 | | |
| [ ] | CI / デプロイのワークフロー | .github/workflows/ | | |
| [ ] | インフラコード | {path} | | `terraform validate` と `plan` の出力 |
| [ ] | 運用手順書 (runbook) | {path} | | |
| [ ] | 監視の設定 (`watch.yml`) | {path} | | |
| [ ] | verify スキル (`verify-<pipeline>`) | .claude/skills/ | | |
| [ ] | 引き継ぐ権限の一覧 | 基本設計書 5.2 | | |

## 2. 検証証跡

各行に、実行したコマンド、日付、結果（引用または実行へのリンク）を書く。実行していない検証は、済にせず 4 章に書く。

| 済 | 検証 | コマンドまたは方法 | 結果・リンク |
| --- | --- | --- | --- |
| [ ] | 全テストが通る | `dbt build` の出力（開発環境） | |
| [ ] | キーと関係の検査が通る | `dbt test` の出力 | |
| [ ] | 層をまたぐ件数・合計が一致する | `verify-<pipeline>` の出力 | |
| [ ] | 契約を破る変更で CI が失敗する | 故意に壊した変更の CI の実行 | |
| [ ] | 再実行しても結果が変わらない | 同じ期間を 2 回実行した件数とキーの合計 | |
| [ ] | 遅れて届いた行が取り込まれる | `compare-periods.sql` の出力 | |
| [ ] | 鮮度の検査が止まったソースで失敗する | `dbt source freshness` の出力 | |
| [ ] | 本番の監視が 1 回通る | 監視の出力と終了コード 0 | |
| [ ] | 権限が設計どおり | 付与の読み戻し (`INFORMATION_SCHEMA.OBJECT_PRIVILEGES`、`bq show`) | |
| [ ] | 分類の検査が通る | `check_classification.py` の終了コード 0 | |
| [ ] | 層と説明の検査が通る | `check_conventions.py` の出力 | |
| [ ] | ロールバックを試行した | 戻した変更のデプロイの実行 | |
| [ ] | 復旧の最初の手順を実行した | runbook の各手順の出力 | |
| [ ] | 費用の上限が設定されている | `bytes-billed-today.sql` の行、設定値 | |
| [ ] | 未使用のテーブルがない | `orphans.sql` の出力。各行の説明 | |
| [ ] | 秘密情報がリポジトリにない | 検索のコマンドと結果が空であること | |

## 3. 設計書との対応

| 済 | 確認 | 結果 |
| --- | --- | --- |
| [ ] | 基本設計書 4.1 のテーブル一覧と、実際のテーブルが一致する | `dbt ls` との差分: {なし / 内容} |
| [ ] | 基本設計書 4.2 の各指標に実装モデルが 1 つある | |
| [ ] | 基本設計書 7 章の各要件に、根拠の種別と根拠がある | `想定` の件数: {n} |
| [ ] | 詳細設計書 2 章がその時点の `catalog.json` から作られている | 生成日: {date} |
| [ ] | 詳細設計書 5 章の各検査が、実際に動いている | |

## 4. 未決事項

決まっていないこと、実行していない検証、既知の制限を、すべて書く。空欄で納品しない。なければ「なし」と書き、その根拠（確認した範囲）を添える。

| 番号 | 内容 | 影響 | 決める人 | 期限 | 状態 |
| --- | --- | --- | --- | --- | --- |

ガイド付きパス (guided-path) の一部対応の項目（スキーマ契約が提供元と未合意、インフラコードの未適用部分、DAG の未作成など）は、ここに「未対応」として書く。

## 5. 申し送り

納品後に運用側が知っておくべきこと。

| 区分 | 内容 |
| --- | --- |
| 既知の制限 | {扱わないケースと理由} |
| 想定のままの値 | {非機能要件で `想定` のまま残っているもの} |
| 次に起きうる変更 | {ソースの変更予定、契約の非推奨日、保持期間の見直し} |
| 初回運用で見る点 | {最初の数日で確認する監視と、見る列} |
| 連絡先 | {所有者、ソースの担当者、通知先} |
| 保証の範囲 | {契約で定めた範囲。この文書は法令や契約条項への適合を示すものではない} |

## 6. 承認

| 役割 | 氏名 | 日付 | 備考 |
| --- | --- | --- | --- |
| 納品者 | | | |
| 受領者 | | | |
```

## Notes for the writer

- Every `[ ]` is ticked by the person who ran the check, with the evidence next to it. Do not tick on trust.
- Section 4 is not allowed to be empty without a reason. A checklist with all boxes ticked and no open item is rarely true; look again at what was assumed.
- Do not tick an item for a check another skill marks partial. Write it as open in section 4.
