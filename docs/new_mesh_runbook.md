# 新网格 ADCIRC 执行流程

本文档面向“用户已经提供一张尽可能好的新网格，仓库内直接开始测试和模拟”的工作场景。

默认前提：

- 新网格已经在仓库外完成主要生成工作
- 本仓库主要负责 `ADCIRC` 输入整理、运行、验证和归档
- 不把 `MATLAB / OceanMesh2D` 作为当前主流程前置条件
- 历史案例与模板已统一归档到 `archive/`，后续如需复用，应从 `archive/runs/` 复制到新的工作目录

## 1. 总体原则

后续所有新网格执行都遵守以下硬规则：

1. 先做 `tide-only`，再做 `storm`。
2. 先做短窗，再做长窗，最后才做整场。
3. 热启动前后必须使用同一张 `fort.14`。
4. 局部水深修补时不要改动开边界节点。
5. 不覆盖已有成功案例，只复制出新目录继续试验。

## 2. 建议目录命名

建议把新网格的工作分成两类目录：

- 基线目录：
  - `<region>/<mesh_tag>_tide<days>d_<cores>c_<yyyymmdd>/`
- 事件目录：
  - `events/<year>/<storm_tag>_<window>_<mesh_tag>_<yyyymmdd>/`

其中：

- `<mesh_tag>` 要能区分网格版本
- `<window>` 用于标记 `1p5d`、`2p5d`、`full`、`segA` 等窗口
- `<yyyymmdd>` 固定写日期，避免目录意义漂移

## 3. 第一步：冻结输入

新网格进入仓库后，第一件事不是直接跑，而是冻结输入版本。

至少要准备：

- `fort.14`
- `fort.13`
- 一个模板 `fort.15`
- `run_adcirc.sh`

执行要求：

- 从已知稳定模板目录复制最小输入集合
  - 推荐从 `archive/runs/` 中已验证的历史基线复制
- 不复制旧 `slurm-*`、旧 `PE*`、旧 `adcprep` 中间产物
- 在新目录 README 或 handoff 中写清新网格来源、日期和用途

## 4. 第二步：网格 QC

任何新网格都必须先过质检，再进入潮汐和风暴测试。

推荐命令：

```bash
python scripts/check_fort14_mesh.py \
  --fort14 <case_dir>/fort.14 \
  --output-dir <case_dir>/mesh_check \
  --top-n 20
```

最低通过条件：

- `Boundary edges not on exterior = 0`
- `Exterior edges not covered by any boundary chain = 0`
- 没有明显重复边界节点链错误
- 没有需要立即返工的极端深度跳变或极端面积比问题

如果这里不过关：

- 先停在网格层修正
- 不要继续生成 `fort.15`
- 更不要直接上风场整场计算

## 5. 第三步：生成潮汐边界

如果是开边界网格，需要先把潮汐边界链打通。

标准链路：

1. 用 `scripts/extract_hamtide_boundary.py` 从 HAMTIDE 提取边界分潮
2. 用 `scripts/build_tidal_fort15.py` 生成目标 `fort.15`

若已有可信的外部 `fort.15` 潮汐边界，可改用：

1. `scripts/extract_fort15_tidal_boundary.py`
2. `scripts/build_tidal_fort15.py`

执行结果要求：

- `fort.15` 中 `NBFR`、开边界节点数、起报时间、运行时长都与当前新网格/案例匹配

## 6. 第四步：先跑短窗 tide-only 冒烟

第一轮正式积分建议只做短窗 `tide-only`。

建议窗口：

- `2 d` 到 `6 d`

目的：

- 快速暴露网格、边界、`fort.15`、时间步长问题
- 确认 `adcprep`、分区、启动脚本和并行绑定方式正常

最低检查项：

- `bash -n run_adcirc.sh`
- `bash -n submit_*.slurm`
- `adcprep` step1 / step2 通过
- `padcirc` 真正进入积分

通过标准：

- 无预处理结构错误
- 无早期 `ErrorElev`
- 能正常生成基本输出

## 7. 第五步：再跑长窗 tide-only 稳定性基线

短窗通过后，再做长窗 `tide-only`。

建议窗口：

- `10 d`
- `30 d`

目的：

- 把新网格和边界的长期稳定性先独立验证掉
- 给后续 storm 案例提供稳定潮汐基线

建议结果：

- 至少保留一个明确跑通的长窗目录作为该网格的标准潮汐基线

如果长窗失败：

- 先在 `tide-only` 路线上定位问题
- 不要跳过它直接开始 storm

## 8. 第六步：搭建 storm 事件目录

`tide-only` 基线通过后，再进入台风事件。

推荐链路：

1. 从稳定基线复制出新的事件目录
2. 生成或放入 `fort.22.raw_besttrack`
3. 用 `aswip` 生成最终 `fort.22`
4. 修改事件窗口对应的 `fort.15`

最低检查项：

- `fort.22` 时间覆盖完整
- `NWS` 与风场文件格式匹配
- 事件起报时间、`RNDY`、输出频率与目标窗口一致

## 9. 第七步：按窗口逐级推进 storm

storm 不要直接上整场，推荐分三级推进。

### 9.1 峰值短窗

建议窗口：

- `1.5 d` 到 `2.5 d`

目标：

- 先拿到一个能完整跑通并可提取站点水位的真实风场案例

### 9.2 稳定长窗

建议窗口：

- `2.5 d` 到 `4 d`

目标：

- 确认模型能跨越短窗之外的主要受灾阶段

### 9.3 全事件或分段续跑

只有在前两级都稳定后再做：

- `full`
- `segA / segB / segC`

执行限制：

- 若采用热启动分段，所有分段必须保持同一张 `fort.14`
- 一旦网格有改动，旧 hotstart 链自动失效，必须重建

## 10. 第八步：结果提取与验证

storm 成功后，至少要整理以下结果：

- `fort.61`
- `fort.63` 或 `maxele.63`（若有）
- `station_water_levels.csv`
- `station_water_level_summary.tsv`

如有配对 `tide-only`，再生成：

- `storm_surge_residual.csv`
- `storm_surge_residual_summary.tsv`

推荐复用：

- `scripts/summarize_fort61_stations.py`

## 11. 第九步：失败时的排错顺序

若作业失败，按下面顺序排：

1. 先看是不是脚本、权限、提交参数或 `adcprep` 问题
2. 再看是不是 `fort.22` 覆盖不足或格式错误
3. 再看是不是 `fort.15` 时间窗、输出控制或时间步长不合适
4. 最后才进入网格局部地形与边界失稳定位

如果需要局部修网格：

- 优先复制出新目录做最小补丁
- 每次只改一个局部原因
- 明确记录改动节点区和理由

## 12. 第十步：归档与交接

每完成一轮新网格测试，必须做三件事：

1. 更新 `handoff.md`
2. 补充 `docs/run_archive_20260417.md` 中的仓库状态结论
3. 标记该目录是：
   - 基线
   - 成功案例
   - 失败调试链
   - 已废弃尝试

交付时至少要写清：

- 改了哪些文件
- 为什么改
- 哪个目录跑通或没跑通
- 关键日志时间点和异常节点
- 下一步应继续哪条线，不该继续哪条线

## 13. 推荐执行顺序摘要

新网格到来后，建议严格按下面顺序推进：

1. 冻结输入目录
2. 做 `fort.14` QC
3. 生成潮汐边界
4. 跑短窗 `tide-only`
5. 跑长窗 `tide-only`
6. 搭建 storm 目录和 `fort.22`
7. 跑峰值短窗 storm
8. 跑稳定长窗 storm
9. 需要时再做整场或分段热启动
10. 整理结果并更新归档

如果这 10 步中的任意一步未通过，就不要跳级继续。
