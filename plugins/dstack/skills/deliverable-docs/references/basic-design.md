# Basic design template (基本設計書)

Copy this to `docs/deliverables/basic-design.md` and fill it. Keep the Japanese headings and their order. The lines starting `出典` say where the content comes from; delete them from the finished document or keep them as links. Replace every `{...}` and delete every hint line. An unfilled section becomes `未決` and goes into section 10.

```md
# {システム名} 基本設計書

## 0. 改訂履歴

| 版 | 日付 | 対象コミット | 変更内容 | 作成者 | 承認者 |
| --- | --- | --- | --- | --- | --- |
| 1.0 | {YYYY-MM-DD} | {commit} | 初版 | {name} | {name} |

## 1. 目的と範囲

### 1.1 目的
{この仕組みが支える意思決定または業務を一文で。}

### 1.2 範囲
- 対象: {対象のデータ、期間、利用者}
- 対象外: {明示的に含めないもの}

### 1.3 用語
用語は `GLOSSARY.md` を正とする。ここには本書で使う用語だけを挙げ、定義は書かずにリンクする。
出典: GLOSSARY.md (data-modeling-docs)

## 2. 全体構成（アーキテクチャ）

### 2.1 構成図
{ソース、取り込み、変換、提供の各層とそれを動かす基盤を 1 枚の図にする。}

### 2.2 構成要素

| 要素 | 役割 | 製品・サービス | 所有者 | 環境 (dev / ci / prod) |
| --- | --- | --- | --- | --- |

### 2.3 設計判断
元に戻しにくい選択（粒度、履歴の持ち方、パーティション、層の分け方）を一覧にし、各記録へリンクする。
出典: docs/decisions/ (data-modeling-docs), architect の 2 案

| 番号 | 判断 | 採用理由 | 却下した案 |
| --- | --- | --- | --- |

## 3. データフロー

### 3.1 全体フロー
{ソースから提供先までの流れを図で示す。層 (staging / intermediate / marts) の境界を明記する。}
出典: dbt docs の系統図、modeling-conventions の層

### 3.2 ソース一覧

| ソース | 提供元 | 取り込み方式 | 更新頻度 | 遅延の目安 | 取り込み列 | 担当者 |
| --- | --- | --- | --- | --- | --- | --- |

出典: 確定した要件 (requirements-grill) の五つのソース事実、ingest-patterns

### 3.3 提供先

| 提供先 | 利用者 | 提供形態 (テーブル / ビュー / ファイル) | 更新タイミング | dbt exposure |
| --- | --- | --- | --- | --- |

出典: 要件の Delivery 行、lineage-impact

## 4. テーブル・指標一覧

### 4.1 テーブル一覧

| 層 | テーブル名 | 粒度（1 行が表すもの） | キー | 更新方式 | 保持期間 | 分類 |
| --- | --- | --- | --- | --- | --- | --- |

列の定義は詳細設計書 2 章に置く。ここには一覧だけを書く。
出典: dbt の `catalog.json` と `manifest.json`、モデル説明の粒度の文、`meta.classification`

### 4.2 指標一覧

| 指標名 | 業務上の意味 | 粒度 | 実装モデル | 所有者 |
| --- | --- | --- | --- | --- |

定義の本文は `METRICS.md` を正とし、ここにはコピーしない。
出典: METRICS.md (definition-grill)

## 5. 権限とセキュリティ

### 5.1 データの分類と取り扱い

| 項目（列またはデータ群） | 分類 | 取り扱い (除外 / 集計 / ハッシュ / 制限) | 閲覧できる対象 |
| --- | --- | --- | --- |

出典: data-protection の分類、`meta.classification` と `meta.audience`

### 5.2 アクセス権限

| 主体 | 役割 | 範囲 | 付与の場所 (インフラコード / dbt grants) |
| --- | --- | --- | --- |

本番への書き込み権限を持つ主体を明記する。
出典: data-protection の最小権限、data-delivery の環境分離

### 5.3 秘密情報の管理
{鍵と認証情報の保管場所、取得方法、ローテーション。値は書かない。}
出典: data-delivery の「秘密をリポジトリに置かない」

### 5.4 行・列の制限と個人データの消去
{行アクセスポリシー、列の制限、個人の消去手順の所在。}
出典: data-protection（制限と消去）。該当しないときは「対象外」と理由を書く。

## 6. 運用概要

| 項目 | 内容 |
| --- | --- |
| 所有者 | {チームの連絡先。個人名にしない} |
| 実行スケジュール | {実行時刻、順序。詳細は詳細設計書 3 章} |
| 鮮度の約束 | {測る列、しきい値、未達の定義、目標、誰に知らせるか} |
| 監視と通知 | {重大度ごとの通知先} |
| 障害時の対応 | {runbook の場所と、最初に行うこと} |
| 変更の流れ | {プルリクエスト、CI、デプロイ、ロールバック} |
| コストの管理 | {上限、スキャン量の見積もり、予算} |

出典: pipeline-ops（鮮度の約束、runbook、コスト）、data-delivery（CI とデプロイ）

## 7. 非機能要件

各行に根拠の種別を付ける: `合意` (顧客と合意した目標)、`実測` (実行した結果。実行へのリンク)、`想定` (未測定の仮定)。`想定` は約束ではない。

| 項目 | 要件 | 根拠の種別 | 根拠・確認方法 |
| --- | --- | --- | --- |
| 可用性 | {鮮度の目標、許容する未達の回数と期間} | | |
| 性能 | {日次バッチの所要時間の上限、1 回のスキャン量の上限} | | |
| バックアップ | {復元できる期間、スナップショットの取得タイミングと有効期限} | | |
| 監査ログ | {記録する操作、保持期間、確認できる人と問い合わせ} | | |
| 保持・削除 | {テーブルごとの保持期間と有効期限} | | |
| データ品質 | {ボリューム、範囲、鮮度、突合の各検査と許容差} | | |
| 拡張性 | {想定するデータ量の増加と、その時の変更点} | | |
| 災害復旧 | {復旧目標時間 (RTO) と復旧時点目標 (RPO)。顧客が決めた値のみ} | | |

出典: pipeline-ops（SLO、再試行、コスト）、data-delivery（復旧）、data-protection（監査、保持）、cost-check

## 8. 前提・制約

- 前提: {例: ソースの更新時刻はロード列で測れる}
- 制約: {例: 本番への書き込みは承認後にデプロイ用サービスアカウントのみ}
- 依存: {外部システムと、停止した時の影響}

## 9. 関連文書

| 文書 | 場所 |
| --- | --- |
| 詳細設計書 | docs/deliverables/detailed-design.md |
| 納品チェックリスト | docs/deliverables/delivery-checklist.md |
| 用語集 / 指標定義 / 決定記録 | GLOSSARY.md / METRICS.md / docs/decisions/ |
| 運用手順書 (runbook) | {path} |

## 10. 未決事項

| 番号 | 内容 | 影響 | 決める人 | 期限 | 状態 |
| --- | --- | --- | --- | --- | --- |
```

## Notes for the writer

- Section 4.1 and 4.2 are lists. Do not paste definitions into them: a duplicate definition drifts from its source (**principle-define-once**).
- A row of 5.2 that grants write on production to a person, not to the deploy service account, is a finding: raise it before the hand-over.
- In section 7, never fill the `合意` column from a guess. If the client has not stated a target, write `想定` and add a line to section 10.
