# Archive Layout

本目录用于统一存放截至 `2026-04-19` 已归档的历史运行目录、日志、图件、中间数据和旧交接记录。
后续还会直接复用的工具与数据集，已经恢复到仓库根目录的 `tools/` 和 `data/`。

## 目录说明

- `docs/`
  - 历史详细交接文件
  - 当前保留文件：
    - `handoff_full_20260417.md`
    - `handoff_full_20260419.md`
- `runs/`
  - 历史 `ADCIRC` 运行目录
  - 包含：
    - `events/`
    - `india/`
    - `westpac_*`
    - `westpac_mesh_iteration_20260418_20260419/`
      - `success/`
      - `failed/`
      - `cancelled_or_partial/`
- `logs/root_slurm/`
  - 原来放在仓库根目录的 `slurm-*.out` / `slurm-*.err`
  - 已新增纳入：
    - `slurm-392.*`
    - `slurm-393.*`
- `root_files/`
  - 原来放在仓库根目录的零散历史产物
  - 例如：
    - `fort.16`
    - `tide_fac.out`
- `results/figures/`
  - 历史图件与验证图片
- `tmp/`
  - 历史临时目录和一次性检查输出

## 当前约定

- 仓库根目录只保留未来继续做新网格测试和模拟所需的活跃层：
  - `docs/`
  - `scripts/`
  - `tools/`
  - `data/`
  - `tc/`
  - `AGENTS.md`
  - `handoff.md`
- 后续新网格测试不要直接在 `archive/` 内继续修改历史目录。
- 如需复用历史案例，先从 `archive/runs/` 复制出新的工作目录，再在根目录下开展新一轮测试。
- 归档摘要文档目前有两份主索引：
  - `docs/run_archive_20260417.md`
  - `docs/run_archive_20260418_20260419.md`
- `2026-04-18` 至 `2026-04-19` 这批西太平洋网格迭代案例，按成功、失败和主动停止三类分开存放在：
  - `archive/runs/westpac_mesh_iteration_20260418_20260419/`
