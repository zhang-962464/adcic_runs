# ADCIRC 运行流程说明

注：截至 `2026-04-17`，仓库级状态摘要见 [run_archive_20260417.md](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/run_archive_20260417.md)，面向“用户提供新网格后直接测试和模拟”的执行流程见 [new_mesh_runbook.md](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/new_mesh_runbook.md)。
历史运行目录已迁入 [`archive/runs/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs)，历史图件、日志和旧交接记录也已迁入 `archive/` 对应子目录；后续还会直接复用的工具和数据集保留在根目录 `tools/` 与 `data/`。

当前建议把本仓库主要视为 `ADCIRC` 运行与验证仓库；网格生成可在仓库外完成后再导入这里，不再把 `MATLAB / OceanMesh2D` 当作当前主流程前置条件。

本文档面向当前仓库，说明一个 `ADCIRC` 天文潮/风暴潮案例从准备到验证的完整流程。重点不是介绍理论，而是解释每一步要做什么、为什么要做、对应的输入输出是什么，以及在本仓库中应使用哪些脚本和目录。

## 1. 总体流程

当前仓库内一个完整的风暴潮模拟通常分成 8 个阶段：

1. 准备基线案例
2. 检查网格和边界
3. 生成天文潮开边界
4. 构建事件 `fort.15`
5. 生成风场强迫 `fort.22`
6. 进行 `adcprep` 预处理
7. 运行 `padcirc`
8. 提取水位并开展验证

如果目标是最终风暴潮水位，推荐顺序是：

1. 先跑 `tide-only`
2. 再跑 `storm`
3. 用 `storm - tide-only` 得到风暴增水

这样做的原因是：

- `tide-only` 可以单独暴露网格、边界、时间步长和 `fort.15` 配置问题
- `storm` 运行失败时，可以快速判断问题出在潮汐部分还是气象强迫部分
- 只有同时有 `tide-only` 和 `storm`，才能分离总水位和风暴增水

## 2. 基线案例准备

### 2.1 这一步做什么

准备一个可以作为模板的 ADCIRC 基线目录。

### 2.2 这一步的意义

基线案例是后续所有事件案例的母体。事件目录通常不是从零搭建，而是复制一个已知可读、可预处理的主案例，再替换其中的时间窗、潮汐边界和风场强迫。

### 2.3 当前仓库中的基线目录

- [archive/runs/westpac_test_open_boundary](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_test_open_boundary)
- [archive/runs/westpac_long_30d_512c](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_long_30d_512c)
- [archive/runs/india/adcirc](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/india/adcirc)

### 2.4 基线目录至少应包含

- `fort.14`
- `fort.13`
- `fort.15`
- `run_adcirc.sh`
- 最好还有 `fort.16`

### 2.5 需要重点确认的内容

- 网格区域是否覆盖目标事件
- 开边界位置是否合理
- `fort.15` 是否能被当前 ADCIRC 版本正常读取
- `run_adcirc.sh` 是否包含 `adcprep` 和 `padcirc` 调用

## 3. 网格与边界检查

### 3.1 这一步做什么

检查 `fort.14` 的节点、单元、开边界和陆边界是否存在明显问题。

### 3.2 这一步的意义

`fort.14` 是最核心的输入文件。网格局部质量差、边界链断裂、陆边界记录不一致、近岸极浅节点等问题，都会在时间积分时表现为早期炸解、非物理振荡或边界反射。

### 3.3 推荐检查项

- 开边界是否连续
- 陆边界节点数是否与记录一致
- 岸线是否被错误拆分成多段
- 近岸是否存在极浅节点或不合理深度跳变
- 是否有狭长瘦三角形、尖角或局部异常密集网格
- 外边界单元边是否都被开边界/陆边界链覆盖
- 是否存在边界链顺序错误，导致边界段并不落在真实外边界上
- 相邻节点之间是否存在异常大的水深跳变
- 相邻单元之间是否存在异常大的面积跃迁

### 3.3.1 当前仓库可直接使用的质检脚本

可直接运行：

```bash
python scripts/check_fort14_mesh.py \
  --fort14 india/adcirc/fort.14 \
  --output-dir data/mesh_qc/india_adcirc
```

该脚本目前会输出：

- `summary.md`
- `uncovered_exterior_edges.csv`
- `boundary_edges_not_exterior.csv`
- `repeated_boundary_nodes.csv`
- `shallow_uncovered_nodes.csv`
- `extreme_depth_jump_edges.csv`
- `extreme_area_ratio_edges.csv`

用途不是自动修网格，而是把最值得人工回到 `fort.14` 检查的节点、边和边界号列出来。

### 3.4 常见问题表现

- `adcprep` 或 `padcirc` 报边界节点统计不一致
- 模拟在前几百步或前几千步炸解
- `ELMAX`、`SPEEDMAX` 在局部节点迅速异常增大
- 同一条海岸线在 `fort.14` 中被拆成多段并共享端点

### 3.5 当前仓库中的经验

西太平洋案例曾出现陆边界链错误拆分问题，导致 `tide-only` 在很早阶段炸解。因此，网格检查必须早于风场构建，否则后续排错成本很高。

## 4. 生成天文潮开边界

### 4.1 这一步做什么

从外部潮汐资料提取开边界上的分潮调和常数，并写入 ADCIRC 可用的潮汐边界配置。

### 4.2 这一步的意义

对于开边界案例，ADCIRC 需要在开边界上施加天文潮强迫。没有这一步，模型只能跑静水或纯风场试验，无法得到合理的总水位。

### 4.3 当前仓库使用的数据和脚本

- 数据目录：[data/hamtide](/beegfs/home/zhangxianghao/work/adcirc_runs/data/hamtide)
- 下载脚本：[scripts/download_hamtide.sh](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/download_hamtide.sh)
- 边界提取脚本：[scripts/extract_hamtide_boundary.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/extract_hamtide_boundary.py)
- `fort.15` 构建脚本：[scripts/build_tidal_fort15.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/build_tidal_fort15.py)
- 潮汐因子程序：[scripts/tide_fac.exe](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/tide_fac.exe)

### 4.4 典型操作

先提取网格开边界上的 HAMTIDE 分潮：

```bash
python scripts/extract_hamtide_boundary.py \
  --fort14 india/adcirc/fort.14 \
  --hamtide-dir data/hamtide \
  --output data/hamtide/processed/india_adcirc_hamtide.csv
```

再根据事件起始时间和时长生成新的 `fort.15`：

```bash
python scripts/build_tidal_fort15.py \
  --template india/adcirc/fort.15 \
  --boundary-csv data/hamtide/processed/india_adcirc_hamtide.csv \
  --start-utc "2023-06-05 00:00:00" \
  --runday 13.875 \
  --tide-fac scripts/tide_fac.exe \
  --output india/events/2023/example_event/fort.15
```

### 4.5 这一步的输入与输出

输入：

- `fort.14`
- HAMTIDE netCDF 数据
- 模板 `fort.15`
- 事件起始时间和持续天数

输出：

- 开边界分潮 CSV
- 带潮汐边界配置的事件 `fort.15`

## 5. 构建事件案例目录

### 5.1 这一步做什么

从基线案例复制一个事件目录，并填入该事件的时间窗、风场原始轨迹和元数据。

### 5.2 这一步的意义

事件目录是一个可独立运行的最小工作单元。这样可以把不同台风、不同参数组合隔离开，避免相互覆盖文件。

### 5.3 当前仓库使用的脚本

- [scripts/list_ibtracs_candidates.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/list_ibtracs_candidates.py)
- [scripts/scaffold_ibtracs_event_case.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/scaffold_ibtracs_event_case.py)

### 5.4 典型操作

先筛选候选台风：

```bash
python scripts/list_ibtracs_candidates.py \
  --fort14 india/adcirc/fort.14 \
  --ibtracs-shp tc/IBTrACS.ALL.list.v04r01.shp \
  --season 2023 \
  --output tc/ibtracs_2023_india_candidates.csv
```

再生成事件目录：

```bash
python scripts/scaffold_ibtracs_event_case.py \
  --base-case india/adcirc \
  --sid 2023156N10067 \
  --candidates tc/ibtracs_2023_india_candidates.csv \
  --boundary-csv data/hamtide/processed/india_adcirc_hamtide.csv \
  --output-dir india/events/2023
```

### 5.5 常见输出文件

- `fort.13`
- `fort.14`
- `fort.15`
- `run_adcirc.sh`
- `fort.22.raw_besttrack`
- `event_metadata.json`
- `prepare_wind.sh`
- `README.md`

## 6. 构建风场强迫 fort.22

### 6.1 这一步做什么

把原始台风轨迹 `fort.22.raw_besttrack` 转换成 ADCIRC 的 `NWS=19` 风场输入 `fort.22`。

### 6.2 这一步的意义

ADCIRC 风暴潮案例通常不直接读取 IBTrACS 原始记录，而是通过 `aswip` 等工具转换成模型所需格式。没有最终 `fort.22`，风暴潮无法运行。

### 6.3 当前仓库中的工具

- 源码目录：[tools/aswip_src](/beegfs/home/zhangxianghao/work/adcirc_runs/tools/aswip_src)
- 构建目录：[tools/aswip_build](/beegfs/home/zhangxianghao/work/adcirc_runs/tools/aswip_build)

### 6.4 典型操作

```bash
cd india/events/2023/biparjoy_2023156N10067
../../../../tools/aswip_build/aswip -n 19 -w fort.22.raw_besttrack
cp NWS_19_fort.22 fort.22
```

### 6.5 这一步需要重点检查

- `fort.22` 是否覆盖整个 `RNDY`
- 事件起始时间是否与 `fort.15` 匹配
- `fort.22` 记录格式是否与当前 ADCIRC 版本兼容
- advisory 数量较多时，是否会出现编号或读入问题

### 6.6 常见失败表现

- `ERROR: nws19get: There aren't enough data in the fort.22 file to cover the entire run time.`
- `aswip` 处理原始轨迹时报格式错误
- `fort.22` 行格式与 ADCIRC 读取格式不一致

## 7. 配置 fort.15

### 7.1 这一步做什么

根据 `tide-only` 或 `storm` 目标，设置 `fort.15` 中的时间窗、强迫选项、输出控制和数值参数。

### 7.2 这一步的意义

`fort.15` 决定了模型到底如何积分。即使 `fort.14` 和 `fort.22` 都正确，`fort.15` 配置错误也会导致无法启动、输出缺失或数值不稳定。

### 7.3 当前项目中需要重点关心的配置

- `NWS`
- `NRAMP`
- `DRAMP`
- `DTDP`
- `REFTIM`
- `RNDY`
- `NOUTGE`
- 风场案例中的气象输出控制段

### 7.4 一般建议

对于初始试跑：

- `tide-only` 使用 `NWS=0`
- `storm` 使用 `NWS=19`
- `DTDP` 先取较保守值，例如 `1 s`
- `NRAMP=1`
- `DRAMP=1`

### 7.5 为什么要先保守设置

初期最重要的是跑通并确认输入一致性，而不是追求极限效率。较小时间步长和缓启动更有利于识别网格和边界问题。

## 8. adcprep 预处理

### 8.1 这一步做什么

将全局网格和输入文件划分成多个子域，供并行版 ADCIRC 使用。

### 8.2 这一步的意义

`padcirc` 是并行求解器，直接运行前必须先通过 `adcprep` 完成分区和子域输入生成。

### 8.3 当前仓库中的执行方式

典型入口脚本：

- [archive/runs/india/adcirc/run_adcirc.sh](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/india/adcirc/run_adcirc.sh)
- [archive/runs/westpac_test_open_boundary/run_adcirc.sh](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_test_open_boundary/run_adcirc.sh)

### 8.4 典型操作

```bash
cd archive/runs/india/events/2023/biparjoy_2023156N10067
./run_adcirc.sh 16 /beegfs/home/zhangxianghao/apprepo/adcirc/app/bin
```

脚本内部通常会做两步：

1. `adcprep` step 1: 生成分区信息
2. `adcprep` step 2: 写出 `PE*` 子目录内的子域输入

### 8.5 需要检查的产物

- `partmesh.txt`
- `metis_graph.txt`
- `PE0000/fort.14`
- `adcprep_step1.log`
- `adcprep_step2.log`

### 8.6 常见问题

- `adcprep` 非零退出但实际已完成
- `partmesh.txt` 未生成
- `PE0000/fort.14` 未生成
- `fort.15` 格式问题导致全局输入解析失败

## 9. padcirc 正式积分

### 9.1 这一步做什么

调用并行求解器进行时间积分，得到水位、流速等结果。

### 9.2 这一步的意义

这是实际生成模拟结果的核心阶段。只有这一阶段完成，才有最终的水位时间序列和最大值场可供分析。

### 9.3 典型操作

如果不通过调度系统，本地命令通常由脚本完成：

```bash
mpirun -np 16 /beegfs/home/zhangxianghao/apprepo/adcirc/app/bin/padcirc
```

如果通过 `Slurm`，则使用 `sbatch` 提交。

### 9.4 运行时主要观察哪些信息

- `TIME STEP`
- `% COMPLETE`
- `ELMAX`
- `SPEEDMAX`
- 是否出现终止错误

### 9.5 如何判断运行是否健康

- 时间步持续推进
- `ELMAX` 和 `SPEEDMAX` 变化平滑，没有突然跳到非物理量级
- 没有在初始阶段快速崩溃
- 不出现风场读入错误、边界错误或内存错误

## 10. tide-only 与 storm 的关系

### 10.1 tide-only 是什么

只施加天文潮边界，不施加台风风场，通常 `NWS=0`。

### 10.2 storm 是什么

同时施加天文潮和风场强迫，通常 `NWS=19`。

### 10.3 为什么必须分开跑

因为最终通常需要三类结果：

- 天文潮水位
- 总水位
- 风暴增水

它们之间的关系是：

```text
风暴增水 = storm 总水位 - tide-only 天文潮水位
```

如果只跑 `storm`，就无法可靠分离风暴增水。

## 11. 水位结果提取

### 11.1 这一步做什么

从 ADCIRC 输出中提取站点或全场水位，用于过程线分析、峰值统计和空间分布制图。

### 11.2 这一步的意义

用户真正需要交付的通常不是“模型跑过了”，而是：

- 哪些站点的水位过程如何
- 峰值水位是多少
- 峰值出现在哪个时刻
- 最大增水分布在哪里

### 11.3 常见结果类型

- 站点水位时间序列
- 全场水位时间序列
- 最大水位
- 最大增水

### 11.4 当前项目中建议保留的结果

- `tide-only` 水位过程
- `storm` 水位过程
- `storm - tide-only` 的增水过程
- 峰值时刻和峰值节点信息

## 12. 天文潮验证

### 12.1 这一步做什么

将模型的天文潮结果与观测潮位站数据进行对比。

### 12.2 这一步的意义

如果天文潮本身相位、振幅或均值偏差很大，那么后续风暴潮验证也会失真。天文潮验证是风暴潮验证的基础。

### 12.3 当前仓库中的相关目录与脚本

- 观测数据：[data/uhslc](/beegfs/home/zhangxianghao/work/adcirc_runs/data/uhslc)
- 天文潮图件：[archive/results/figures/tidal_validation](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/results/figures/tidal_validation)
- 天文潮图件：[archive/results/figures/tidal_validation_direct](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/results/figures/tidal_validation_direct)
- 脚本：
  - [scripts/fetch_uhslc_hourly.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/fetch_uhslc_hourly.py)
  - [scripts/analyze_uhslc_harmonics.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/analyze_uhslc_harmonics.py)
  - [scripts/plot_uhslc_vs_hamtide.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/plot_uhslc_vs_hamtide.py)
  - [scripts/plot_tidal_level_comparison.py](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/plot_tidal_level_comparison.py)

### 12.4 需要比较的内容

- 振幅
- 相位
- 时序过程线
- 均值偏移
- 峰谷时间偏差

## 13. 风暴潮验证

### 13.1 这一步做什么

将 `storm` 模拟得到的总水位或增水与事件期间的实测水位进行比较。

### 13.2 这一步的意义

这一步决定模型是否真正具备对历史台风事件的解释和重现能力。

### 13.3 需要准备的内容

- 事件对应的观测水位
- 站点坐标与模型节点匹配关系
- `storm` 模拟结果
- `tide-only` 模拟结果

### 13.4 推荐比较对象

- 总水位过程线
- 峰值总水位
- 峰值增水
- 峰现时间

## 14. 当前仓库推荐的标准工作流

对于当前仓库，建议按以下顺序执行：

1. 选定基线目录，例如 [archive/runs/india/adcirc](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/india/adcirc)
2. 检查 `fort.14`
3. 用 HAMTIDE 生成开边界分潮 CSV
4. 构建事件 `fort.15`
5. 先复制出 `tide-only` 目录并运行
6. 若 `tide-only` 稳定，再构建 `fort.22`
7. 运行 `storm`
8. 提取总水位、天文潮水位和风暴增水
9. 与潮位站观测对比

## 15. 常见阻塞点汇总

### 15.1 网格问题

- 陆边界链错误拆分
- 局部极浅节点
- 开边界位置不合理

### 15.2 fort.15 问题

- 参数顺序与 ADCIRC 版本不匹配
- `NWS` 对应段落不完整
- 输出控制段缺失或位置错误

### 15.3 fort.22 问题

- 时间长度不足
- 起始时间与 `fort.15` 不匹配
- 行格式不被 `ADCIRC` 或 `aswip` 接受

### 15.4 运行问题

- `adcprep` 日志显示完成但返回非零
- `padcirc` 初期炸解
- 运行时间过长，需要提高核数

## 16. 最终交付通常包含什么

一个完整的事件结果建议至少包括：

- 事件目录
- `tide-only` 结果
- `storm` 结果
- 站点总水位过程线
- 站点风暴增水过程线
- 全场最大水位图
- 全场最大增水图
- 与观测对比的图和统计指标

## 17. 文档使用建议

如果后续要扩展新区域或新事件，建议优先复用以下思路：

- 基线目录保持稳定
- 每个事件单独建目录
- 先 `tide-only`，再 `storm`
- 每次改动都记录到 `handoff.md`

这样可以把数值稳定性问题、输入格式问题和事件数据问题分层隔离，减少反复排查成本。
