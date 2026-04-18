# AGENTS.md

## 1. 项目目标

- 在当前工作区内维护和扩展 ADCIRC 运行案例。
- 优先支持历史台风引起的风暴潮模拟与验证，重点区域为西太平洋和印度洋。
- 在现有案例基础上迭代，优先最小改动，避免引入无关重构。

## 2. 项目结构概览

- `westpac_test_open_boundary/`
  - 西太平洋开边界测试案例。
  - 包含 `fort.13`、`fort.14`、`fort.15`、`fort.16`、`run_adcirc.sh` 及分区结果。
- `westpac_long_30d_512c/`
  - 西太平洋 30 天、512 核长时段案例。
  - 包含 `fort.*` 输入文件、`run_adcirc.sh`、`submit_512c.slurm`、`slurm-*.out/err` 及分区结果。

## 3. 启动 / 测试 / lint 命令

- 本地运行：
  - `cd westpac_test_open_boundary && ./run_adcirc.sh 16 /path/to/adcirc/bin`
  - `cd westpac_long_30d_512c && ./run_adcirc.sh 512 /path/to/adcirc/bin`
- 集群提交：
  - `cd westpac_long_30d_512c && sbatch submit_512c.slurm`
- Shell 语法检查：
  - `bash -n westpac_test_open_boundary/run_adcirc.sh`
  - `bash -n westpac_long_30d_512c/run_adcirc.sh`
  - `bash -n westpac_long_30d_512c/submit_512c.slurm`
- lint：
  - 若环境中有 `shellcheck`，执行：
  - `shellcheck westpac_test_open_boundary/run_adcirc.sh`
  - `shellcheck westpac_long_30d_512c/run_adcirc.sh`
  - `shellcheck westpac_long_30d_512c/submit_512c.slurm`
- 说明：
  - 当前仓库未发现独立的测试框架或统一 lint 配置。
  - 如任务涉及 ADCIRC 输入文件修改，至少需要完成脚本语法检查、输入一致性检查和一次小规模试跑或预处理验证。

## 4. 代码修改原则

- 优先最小改动，先复用现有案例目录、脚本和输入模板。
- 不做无关重构，不顺手改动与当前任务无关的目录或文件。
- 修改前先确认运行目录、网格范围、强迫数据和目标场景是否匹配。
- 对 `fort.15`、提交脚本和运行脚本的改动应保持可追踪，并说明改动原因。
- 不删除或覆盖已有运行结果，除非任务明确要求。

## 5. 完成标准

- 目标任务对应的输入、脚本或文档已完成最小必要修改。
- 改动范围清晰，且只涉及当前任务所需文件。
- 已执行可行的验证步骤，并记录结果。
- 若无法完成完整运行，需明确阻塞点、缺失数据和下一步建议。
- 最终汇报需说明：
  - 改了哪些文件
  - 为什么修改
  - 验证结果如何
  - 尚存哪些风险或未完成项

## 6. 交接要求

- 每次任务完成后更新仓库根目录 `handoff.md`。
- `handoff.md` 至少应包含：
  - 本次目标
  - 实际修改文件清单
  - 已完成验证
  - 未解决问题 / 风险
  - 下一个执行者的建议下一步
