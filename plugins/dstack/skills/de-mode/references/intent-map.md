# Plain words to skills

The user says what they want or what hurts, in their own words and any language. This table is how you pick the skill or playbook. The user never has to name one, and you never ask them to choose. The Japanese phrases are examples of wording to match, not a closed list: match the situation, not the exact words.

How to use it:

1. Find the row whose situation the user describes. When two rows fit, take the one for the symptom that was observed (a wrong number) over the one for a wish (a cleaner layout), and run the playbook, which names the other skills in order.
2. Say in one plain sentence what you will do, in the user's words, without skill names. In `confirm-each` mode, wait for a yes first ([approval modes](approval-modes.md)).
3. Open the named skill or playbook and follow it. Name skills only in the work trail and in a closing `Used:` line.
4. When no row fits, ask one question about the goal, never about skills. When the work is large, cross-cutting, or unattended, route to **figure-it-out**.

Skills are in backticks and playbooks in bold. A row that names several lists them in the order they run.

| situation (English) | everyday Japanese | route |
| --- | --- | --- |
| a number is wrong, two reports disagree, a table is late, a job failed, rows went missing | 数字が合わない、レポート同士で数字が違う、データが来ていない、昨日のジョブが落ちた、件数が減った | **Incident**, `incident-triage` |
| a new table, mart, or report is wanted | 新しいテーブルを作りたい、集計を作りたい、マートがほしい、このデータを分析できるようにしたい | **New model**, `requirements-grill` first when the decision, grain, freshness, or history is unstated |
| the request is vague or has no stated purpose | 要望がふわっとしている、何を作ればいいか決めたい、頼まれたけど詳細が分からない | `requirements-grill` |
| a metric or term is new, changed, or means different things | 指標の定義を決めたい、「売上」の意味が人によって違う、KPIを変えたい、用語を整理したい | **Metric change**, `definition-grill`, `data-modeling-docs` |
| a column or table changes shape, type, key, or partitioning | カラムを追加・変更・削除したい、型を変えたい、テーブルを置き換えたい、パーティションを変えたい | **Schema change**, `schema-diff`, `lineage-impact` |
| what breaks if this changes, who reads this table | これを変えたら何に影響する、誰がこのテーブルを使っている、消しても大丈夫か | `lineage-impact` |
| the bill is high, queries scan too much, something is slow | クエリ代が高い、スキャン量が多い、遅い、コストを抑えたい | **Cost issue**, `cost-check` |
| history must be recomputed | 過去分をやり直したい、バックフィルしたい、再集計したい、修正を過去に反映したい | **Backfill**, `ingest-patterns` |
| a new source, how to pull from it, a delivery is missing, short, or repeated | 新しいデータソースを取り込みたい、取り込みが欠けた、同じデータが二重に入った、APIやファイルから取りたい | `source-landing`, `ingest-patterns` |
| incremental loads, duplicates, late rows, deleted rows | 増分更新にしたい、重複している、遅れて届くデータがある、削除を反映したい | `ingest-patterns` |
| a model's logic is wrong or needs to change | モデルの計算が間違っている、ロジックを直したい、変更が正しいか確かめたい | `test-first-data` (and **Incident** when the cause is unknown) |
| prove a pipeline works, repeatably | ちゃんと合っているか確認したい、毎回確かめる仕組みがほしい、検証用の手順を作りたい | `quality-watch`, `test-first-data` |
| run a pipeline in production, alerts, owners, runbooks | 本番で動かしたい、アラートを設定したい、担当者を決めたい、障害時の手順書がほしい | `pipeline-ops` |
| personal data, access rights, who read a table, erasure | 個人情報を扱う、権限を整理したい、誰が見たか知りたい、削除依頼が来た | `data-protection` |
| dev, ci, and prod environments, CI, deploys, rollbacks, retiring a table | 環境を分けたい、CIを入れたい、本番に出したい、元に戻したい、テーブルを廃止したい | `data-delivery` |
| dashboards or other teams read the data, a number differs per report, unread tables | ダッシュボードの数字が違う、他チームにデータを渡したい、使われていないテーブルを整理したい | `data-consumption` |
| dbt project layout, history of a dimension, partition column | dbtの構成を整えたい、履歴を持つディメンション（SCD2）にしたい、パーティション列を決めたい | `modeling-conventions` |
| work for another team or a client, an approved scope, extra requests | 他チームや顧客からの依頼、スコープを固めたい、追加の要望が来た、承認をもらいたい | `requirements-agreement` |
| hand-over documents for a contracted pipeline | 基本設計書、詳細設計書、納品チェックリストを作りたい、納品する | `deliverable-docs` |
| the environment, permissions, or approvals belong to someone else | 権限がない、本番はお客様の環境、承認をもらわないと反映できない | **Constrained environment** |
| build a whole pipeline from the request to retirement, or the user is new to this | 最初から最後まで作りたい、データ基盤の作り方が分からない、抜け漏れなく進めたい | **Guided path** |
| clean up SQL without changing its result | SQLを読みやすく整理したい、ネストを減らしたい | `sql-unslop` |
| review a SQL diff | SQLの変更をレビューしてほしい | the `sql-reviewer` agent |
| design or explain code outside the warehouse | この処理はどう動いている、なぜこうなっている、どこに置くべきか、設計を考えたい | `how`, `why`, `architect` |
| a PR's CI fails, watch a PR | CIが落ちた、PRの状況を見ていて | `fix-ci`, **Babysit** |
| change how dstack itself behaves: models, the routing hook, how often it asks | 設定を変えたい、確認を減らしたい、確認を増やしたい、モデルを選びたい | `setup-dstack` |
| say it plainly | もっと分かりやすく言って、専門用語なしで説明して | `bro`, `teach` |
