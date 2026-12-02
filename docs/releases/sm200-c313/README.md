# A / C 全量科研结果

[查看 q 前十的参数点和十种模型结构](top10.md) · [下载全部 346,500 个暗物质参数点及模型卡](https://github.com/wsunamoutlook-prog/dm_discovery/raw/refs/heads/main/docs/releases/sm200-c313/SM200-all-points.csv.gz)

## 从仓库直接分析

仓库里的 `SM200-all-points.csv.gz` 是一张完整的暗物质参数点表。在已有仓库的 main 分支运行 `git pull --ff-only`，即可获得全部行。解压后可用表格软件打开，Python 和 R 也可直接读取 gzip。按 `q` 或 `reward` 从高到低排序，可查看任意前 N 名。同一模型结构可能有多个点入榜。

每行包含路线、轮次、点编号、状态、粒子、质量、能级劈裂、分数和完整的 `card_json`。该模型卡保存了相互作用项、耦合和模型参数。C314 的部分记录只填入实际归档的字段。联合键 `(arm, round_no, point_id)` 标识一个点。质量单位为 GeV，劈裂单位为 keV。空值表示该字段没有记录。

| 范围 | 暗物质参数点 | 有 q 的点 |
|---|---:|---:|
| A1–A200 | 73,200 | 66,709 |
| C1–C313 | 273,000 | 258,004 |
| C314 已评分部分 | 300 | 300 |
| 合计 | 346,500 | 325,013 |

C314 的 300 个已评分点标记为 `round_closed=0`。该轮还有 100 个只有预留记录的点。C232、C240、C243 还各有一次标准模型背景计算，详情保存在下面数据库的 `rounds` 表中。

## 一次取得完整拟合记录

在仓库根目录运行以下命令。首次运行通过已经登录本私有仓库的 GitHub CLI 自动下载三份指定的科研附件（合计约 645 MB），校验 SHA-256，并在本地建立 SQLite 数据库。需要 Python 3、`gh` 和 `zstd`。运行完成后，可离线反复查询同一个数据库。

```sh
python3 release/build_sm200_results.py
```

数据库路径为 `sm200-analysis/SM200-all.sqlite`。使用已有备份时可传入 `--archives 备份目录`。数据库约 4.2 GiB；从 GitHub 首次建库建议预留 6 GiB 本地空间。已安装 SQLite 的电脑可直接查询，例如在仓库根目录运行：

```sh
sqlite3 -header -column sm200-analysis/SM200-all.sqlite \
  'SELECT arm,round_no,point_id,mass_GeV,delta_keV,q,reward FROM points
   WHERE q IS NOT NULL ORDER BY q DESC,arm,round_no,point_id LIMIT 10;'
```

在 `points.record_json` 可取回该点的全部归档字段和已保存的拟合诊断。`models.card_json` 提供统一的模型卡入口。`rounds.record_json` 包含全部 513 个闭合轮次的原始科研记录，包括跳过和背景提案。运行 `python3 release/export_sm200_results.py` 还会在数据库旁生成适合表格软件的 `SM200-points-ranked.csv`，全部行按 q 降序排列，模型卡可通过点编号查询。以下查询直接取出 C311 最高分点的模型卡：

```sql
SELECT card_json FROM models
WHERE arm='C' AND round_no=311 AND point_id='r0311_p0177';
```

## 一次下载 Release 的全部附件

要连账本、已归档检查点和历史回执一起保存在本机，可在已登录的 GitHub CLI 中运行一条命令：

```sh
gh release download sm200-backup-20261201 --repo wsunamoutlook-prog/dm_discovery --dir sm200-raw-backup --skip-existing
```

下载后可用 `python3 release/build_sm200_results.py --archives sm200-raw-backup` 直接读取这些文件。

## 数据来源

本版使用 deterministic-evaluator-0.30.1 与近似重分析（approximate_recast），global_pvalue=null。数据库的 `metadata` 表记录了源码、数据集和输入压缩包的 SHA-256。逐调用工作文件和续跑所需的检查点另有各自的备份边界。[科研快照与科学身份](../SM200-C313-results.json) · [原始备份 Release](https://github.com/wsunamoutlook-prog/dm_discovery/releases/tag/sm200-backup-20261201)
