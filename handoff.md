# Handoff

## 2026-04-19 项目总梳理与归档

- 本次目标：
  - 梳理仓库根目录截至 `2026-04-19` 的已运行项目。
  - 将成功、失败和主动停止的案例分别归档。
  - 压缩根目录 `handoff.md`，同时保留完整历史交接全文。
- 实际修改文件清单：
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
  - [`archive/README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/README.md)
  - [`docs/run_archive_20260417.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/run_archive_20260417.md)
  - [`docs/run_archive_20260418_20260419.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/run_archive_20260418_20260419.md)
  - [`archive/runs/westpac_mesh_iteration_20260418_20260419/README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_mesh_iteration_20260418_20260419/README.md)
  - [`archive/docs/handoff_full_20260419.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/docs/handoff_full_20260419.md)
- 实际归档动作：
  - 新建 [`archive/runs/westpac_mesh_iteration_20260418_20260419/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_mesh_iteration_20260418_20260419)
  - 归档 `14` 个 `success/validated` 案例
  - 归档 `2` 个 `success/smoke_or_reference` 案例
  - 归档 `31` 个 `failed/unstable` 案例
  - 归档 `4` 个 `cancelled_or_partial` 案例
  - 将根目录 `slurm-392.out/.err` 和 `slurm-393.out/.err` 移入 [`archive/logs/root_slurm/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/logs/root_slurm)
- 已完成验证：
  - 仓库根目录现只保留活跃层：
    - `AGENTS.md`
    - `archive/`
    - `data/`
    - `docs/`
    - `handoff.md`
    - `logs/`
    - `scripts/`
    - `tc/`
    - `tools/`
    - `v35_point_bounds_lat1554_rightgapfill/`
    - `v37_point_bounds_lat1554_native_auto/`
  - [`archive/runs/westpac_mesh_iteration_20260418_20260419/README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_mesh_iteration_20260418_20260419/README.md) 已写入完整目录清单与经验归纳
  - [`docs/run_archive_20260418_20260419.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/run_archive_20260418_20260419.md) 已承接上一批归档说明
  - [`archive/docs/handoff_full_20260419.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/docs/handoff_full_20260419.md) 已保留压缩前完整 handoff，并将已迁移运行目录链接改到 archive 新路径

## 当前结论

- 最稳的可复用潮汐长窗基线仍然是：
  - [`archive/runs/westpac_mesh_iteration_20260418_20260419/success/validated/external_dontaipinyang_tide30d_256c_20260417`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_mesh_iteration_20260418_20260419/success/validated/external_dontaipinyang_tide30d_256c_20260417)
  - [`archive/runs/westpac_mesh_iteration_20260418_20260419/success/validated/westpac_v27_baseline_auto2_tide30d_256c_20260418`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_mesh_iteration_20260418_20260419/success/validated/westpac_v27_baseline_auto2_tide30d_256c_20260418)
- 本批最重要的成功经验：
  - `v27 baseline auto2` 这条线同时覆盖 smoke、`2 d`、`30 d` 和 `Saola hkpeak`，适合作为新试验出发点。
  - trimmed / open-boundary 路线在事件窗和短潮窗可以稳定，但长窗仍需单独验证。
  - `external 风格 fort.15 + compatible fort.13` 已把 `v43` 推到 `30 d` 稳定。
- 本批最重要的失败经验：
  - 仅靠 shoreline、point bounds、gap fill、局部 refine 等网格修补，并不会自动带来潮汐稳定。
  - `fort.13 / fort.15` 组合与网格本身同等关键，不能把 blowup 简单归因到 `fort.14`。
  - [`westpac_v45_v27style_min1000_tide30d_256c_20260419_extparams`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_mesh_iteration_20260418_20260419/failed/unstable/westpac_v45_v27style_min1000_tide30d_256c_20260419_extparams) 在约第 `9.84 d` 失败，说明“`2 d` 通过”不代表“`30 d` 稳定”。

## 当前仓库状态

- 归档总索引：
  - [`archive/README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/README.md)
  - [`docs/run_archive_20260417.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/run_archive_20260417.md)
  - [`docs/run_archive_20260418_20260419.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/run_archive_20260418_20260419.md)
- 完整历史 handoff：
  - [`archive/docs/handoff_full_20260417.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/docs/handoff_full_20260417.md)
  - [`archive/docs/handoff_full_20260419.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/docs/handoff_full_20260419.md)
- 当前仍保留在根目录的活跃源目录：
  - [`v35_point_bounds_lat1554_rightgapfill/`](/beegfs/home/zhangxianghao/work/adcirc_runs/v35_point_bounds_lat1554_rightgapfill)
  - [`v37_point_bounds_lat1554_native_auto/`](/beegfs/home/zhangxianghao/work/adcirc_runs/v37_point_bounds_lat1554_native_auto)

## 未解决问题 / 风险

- `v35_point_bounds_lat1554_rightgapfill/` 下存在用户新增的网格与输入文件，本次没有归档或改动。
- `v37_point_bounds_lat1554_native_auto/` 仍保留为活跃源目录，本次未纳入成功/失败分类。
- `failed/unstable/` 中很多目录仍有排错价值，但不应继续原地叠加修改。

## 建议下一步

1. 新一轮西太平洋试验优先从 `success/validated` 目录复制新工作目录，不要从失败目录继续原地改。
2. 若继续处理细网格，优先对照 `v43 30 d extparams` 与 `v27 baseline auto2 30 d`，再决定是否继续追 `v45`。
3. 下一批目录归档时，继续沿用：
   - 批次 `README`
   - `docs/run_archive_<date>.md`
   - `archive/docs/handoff_full_<date>.md`
