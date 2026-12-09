# Detailed design template (詳細設計書)

Copy this to `docs/deliverables/detailed-design.md`. It describes how the basic design is met, for the person who will maintain the pipeline. Fill it after the models, schedule, and checks exist, and paste the output of the commands it names. Keep the Japanese headings and their order.

```md
# {システム名} 詳細設計書

## 0. 改訂履歴

| 版 | 日付 | 対象コミット | 変更内容 | 作成者 |
| --- | --- | --- | --- | --- |

対応する基本設計書の版: {x.y}

## 1. 構成と命名

- リポジトリ構成: {ディレクトリと役割}
- 層と命名規則: {staging / intermediate / marts の接頭辞と、各層が読んでよい層}
- 環境: {dev / ci / prod のプロジェクト、スキーマ、認証}

出典: modeling-conventions（層）、data-delivery（環境分離）。`dbt ls` の出力を貼る。

## 2. テーブル定義

テーブルごとに 1 節を作る。列の表は手で書かず、次のコマンドの出力から作る。

    dbt docs generate --target {dev}

出典: `target/catalog.json`（実際の型）、`target/manifest.json`（説明、テスト、メタ情報）

### 2.{n} {テーブル名}

| 項目 | 内容 |
| --- | --- |
| 層 / 物理名 | {layer} / {project.schema.table} |
| 粒度 | {1 行が表すもの} |
| キー | {列} （検査: unique, not_null） |
| 更新方式 | {table / view / incremental / snapshot}、{キー、フィルタ、遅延の吸収幅} |
| パーティション・クラスタ | {列、粒度、`require_partition_filter`} |
| 保持期間 | {期間、有効期限の設定値} |
| 契約 (contract) | {強制の有無、バージョン、非推奨日} |
| 上流 / 下流 | {依存するモデルとソース / 読む側} |
| 所有者 | {連絡先} |

| 列名 | 型 | NULL | 説明 | 分類 | 備考（検査、由来） |
| --- | --- | --- | --- | --- | --- |

## 3. 変換ロジック

モデルごと、または処理のまとまりごとに書く。SQL の全文は貼らず、ファイルへリンクする。

### 3.{n} {モデル名}

- 入力: {モデルまたはソースと、結合キー}
- 粒度の変化: {入力の粒度 → 出力の粒度。結合は各側の粒度を書く}
- 処理: {番号付きの手順。フィルタ、結合、集計、重複排除、履歴の扱い}
- 業務ルール: {指標や用語への参照。定義は METRICS.md を正とする}
- 取り込みの扱い: {遅れて届く行、再送、削除、スキーマ変更への対応 (ingest-patterns)}
- 例外と既知の制限: {扱わないケースと理由}
- 実装: {ファイルパス}

出典: モデルの SQL、`ingest-patterns` の五つのソース事実、`definition-grill` の判断

## 4. スケジュール

### 4.1 実行順序

| 順 | タスク | 起動条件 | 再試行回数 | 再試行間隔 | タイムアウト | 失敗時の扱い |
| --- | --- | --- | --- | --- | --- | --- |

順序はデータの流れに従う: 取り込み、鮮度の確認、構築、監視。
再試行とタイムアウトの合計は、鮮度のしきい値に収まっていること。合計: {分} / しきい値: {分}。

### 4.2 実行時刻と依存
{実行時刻、タイムゾーン、上流の完了待ち、同時実行の制限。}

### 4.3 デプロイ
{マージから本番反映までの流れ、承認者、ロールバック手順。}

出典: pipeline-ops（再試行、順序）、data-delivery（CI、デプロイ）

## 5. 品質チェック

| 番号 | 対象 | 検査の内容 | 種別 (dbt テスト / verify / 監視) | 重大度 | 通知先 | 実行タイミング | 失敗時の初動 |
| --- | --- | --- | --- | --- | --- | --- | --- |

必ず含める: キーの一意性と NOT NULL、他モデルとの関係、層をまたぐ件数・合計の突合、鮮度、ボリューム、値の範囲。
各検査について、故意に壊したデータで失敗することを確認した実行の記録を付ける。
出典: test-first-data、quality-watch（`verify-<pipeline>`、監視）、pipeline-ops（重大度と通知先）

## 6. リカバリ手順

### 6.1 テーブルごとの復旧

| テーブル | 復元できる期間 | 事前の対策 (スナップショット、有効期限) | 復元手順の節 |
| --- | --- | --- | --- |

### 6.2 手順
障害の種類ごとに、番号付きの手順を書く。種類: 値が誤っている、遅れている、欠けている、ロードが失敗した、誤った書き込みがあった。
各手順の最初は、書き込みを止めること（スケジュールの一時停止）。次に原因の層を特定する (incident-triage)。SQL を変える前に、この順を守る。

1. 検知: {どの通知か}
2. 停止: {何を止めるか}
3. 切り分け: {incident-triage の手順}
4. 復元: {コマンド。時点、対象、復元先}
5. 確認: {復元後に実行する検査と期待値}
6. 再開と報告: {再開の条件、連絡先}

### 6.3 バックフィル
{期間、バッチの幅、予定スキャン量 (dry run)、完了済みの記録、実行の承認者。実行は承認を待つ。}

### 6.4 個人データの消去
{消去の対象、キー、手順。該当しないときは「対象外」と理由。}

出典: data-delivery（誤った書き込みからの復旧）、ingest-patterns（バックフィル）、incident-triage、pipeline-ops（runbook）。各手順の最初の 1 ステップを実際に実行した出力を付ける。

## 7. 構成管理

- インフラコード: {場所、管理対象。管理していないものは一覧にする}
- 鍵と認証情報: {名前と保管場所。値は書かない}
- 依存: {dbt、パッケージ、ランタイムの版}
- CI/CD: {ワークフローのパス}

## 8. 未決事項

| 番号 | 内容 | 影響 | 決める人 | 期限 | 状態 |
| --- | --- | --- | --- | --- | --- |
```

## Notes for the writer

- Section 2 is generated. If a column description is missing in the output, fix the YAML, not the document (**modeling-conventions**, section 5).
- Section 6 is the part a stranger reads at night. Write every step as a command to run, and show the output of its first step from a real run (**pipeline-ops** runbook).
- A recovery time you did not measure is `想定`. Do not write a time you have not run.
