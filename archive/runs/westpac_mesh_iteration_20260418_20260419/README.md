# West Pacific Mesh Iteration Batch (2026-04-18 to 2026-04-19)

本批次归档的是 `2026-04-18` 到 `2026-04-19` 在仓库根目录生成的一整轮西太平洋网格迭代、潮汐边界补配、`Saola` 事件窗和 external 参数对照案例。`2026-04-19` 已统一从仓库根目录迁入此处，根目录只保留活跃网格源、脚本和文档层。

完整过程记录见：

- `archive/docs/handoff_full_20260419.md`
- `docs/run_archive_20260418_20260419.md`

## 目录结构

- `success/validated/`
  - `14` 个已完整跑通或已证明可复用的案例
- `success/smoke_or_reference/`
  - `2` 个 smoke / 预处理成功、可作参考模板的案例
- `failed/unstable/`
  - `31` 个明确失败或失稳案例
- `cancelled_or_partial/`
  - `4` 个因策略切换主动停止或未完整结束的案例

## 成功案例与经验

- `external_dontaipinyang_tide30d_256c_20260417`
  - `30 d` 天文潮完整完成，是 external 风格 `fort.15` 与开边界强迫口径的直接参考基线。
- `westpac_v27_baseline_auto2_*`
  - 从 smoke、`2 d`、`30 d` 到 `Saola hkpeak` 都有成功样本，说明这条线是当前最稳的通用 baseline。
- `westpac_v39_open100km_min500_trimmed_*` 与 `westpac_v40_open70km_min1000_trimmed_saola_hkpeak_*`
  - 说明 trimmed / open-boundary 路线在事件窗和短潮窗下可以稳定，但长窗仍要单独验证。
- `westpac_v43_v27style_min3000_tide30d_256c_20260419_extparams`
  - 说明 external 风格 `fort.15` 加兼容版 `fort.13` 可以把 `v43` 推到 `30 d` 稳定。
- `westpac_v45_v27style_min1000_tide2d_20260419_extparams_slurm256`
  - 说明同一套参数能把 `v45` 从短窗 blowup 拉到 `2 d` 稳定，但还不能外推成 `30 d` 稳定。

## 失败案例与经验

- `shore2km`、`port_refine`、`v31-v42 tide-only` 线大多仍在短窗内 `ErrorElev` 或 blowup。
- `v43 / v45` 原参数 rerun 在 `2 d` 左右仍会失稳，说明参数口径和 `fort.13 / fort.15` 组合与网格质量同等重要。
- `westpac_v45_v27style_min1000_tide30d_256c_20260419_extparams` 在约第 `9.84 d` 失败，说明“`2 d` 通过”不能替代长时序验证。
- `cancelled_or_partial` 目录保留的是当时有价值但未走完的分支，后续不应直接当成成功基线继续叠加修改。

## 清单

### success/validated

- `external_dontaipinyang_tide30d_256c_20260417`
- `westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418`
- `westpac_v27_baseline_auto2_tide2d_20260418`
- `westpac_v27_baseline_auto2_tide2d_20260418_rerun_slurm256`
- `westpac_v27_baseline_auto2_tide30d_256c_20260418`
- `westpac_v33_point_bounds_lat1543_saola_hkpeak_2p5d_20260418_slurm`
- `westpac_v38_point_bounds_lat1554_native_auto_clean_saola_hkpeak_2p5d_20260418_slurm`
- `westpac_v39_open100km_min500_trimmed_saola_full_20260418_slurm256`
- `westpac_v39_open100km_min500_trimmed_saola_hkpeak_2p5d_20260418_slurm256`
- `westpac_v39_open100km_min500_trimmed_tide2d_20260418_slurm256`
- `westpac_v40_open70km_min1000_trimmed_saola_hkpeak_2p5d_20260418_slurm256`
- `westpac_v43_v27style_min3000_tide2d_20260419_extparams_slurm256`
- `westpac_v43_v27style_min3000_tide30d_256c_20260419_extparams`
- `westpac_v45_v27style_min1000_tide2d_20260419_extparams_slurm256`

### success/smoke_or_reference

- `westpac_after_sms_fix_ob5m_tide2d_20260417`
- `westpac_v27_baseline_auto2_smoke_20260418`

### failed/unstable

- `westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417`
- `westpac_after_sms_fix_ob5m_tide30d_256c_20260417`
- `westpac_after_sms_fix_pw13only_tide30d_256c_20260418`
- `westpac_v27_port_refine_polygon_matlab_1km_2km_fill_closed_tide2d_20260418_blowupcheck`
- `westpac_v27_port_refine_polygon_matlab_1km_2km_tide2d_20260418_blowupcheck`
- `westpac_v27_shore2km_iter100_saola_hkpeak_2p5d_20260418`
- `westpac_v27_shore2km_iter100_saola_hkpeak_2p5d_20260418_slurm`
- `westpac_v27_shore2km_iter100_saola_hkpeak_2p5d_20260418_slurm128`
- `westpac_v27_shore2km_iter100_tide2d_20260418`
- `westpac_v27_shore2km_iter100_tide2d_20260418_slurm`
- `westpac_v27_shore2km_iter100_tide2d_20260418_slurm128`
- `westpac_v27_shore2km_tide2d_20260418_parallel23_test`
- `westpac_v31_point_bounds_tide2d_20260418_slurm`
- `westpac_v33_point_bounds_lat1543_tide2d_20260418_slurm`
- `westpac_v35_point_bounds_lat1554_rightgapfill_saola_hkpeak_2p5d_20260418_slurm`
- `westpac_v35_point_bounds_lat1554_rightgapfill_tide2d_20260418_slurm`
- `westpac_v38_point_bounds_lat1554_native_auto_clean_tide2d_20260418_slurm`
- `westpac_v38_point_bounds_lat1554_native_auto_clean_tide2d_20260418_slurm_dt1`
- `westpac_v39_open100km_min500_trimmed_tide10d_256c_20260418`
- `westpac_v39_open100km_min500_trimmed_tide10d_dt1_256c_20260418`
- `westpac_v40_open70km_min1000_trimmed_tide2d_20260418_slurm256`
- `westpac_v41_open100km_min1000_dist3_cleantrim_tide2d_20260418_slurm256`
- `westpac_v41_open100km_min1000_dist3_cleantrim_tide2d_cf005_20260418_slurm256`
- `westpac_v41_open100km_min1000_dist3_cleantrim_tide2d_pw13_20260418_slurm256`
- `westpac_v42_open100km_min1000_dist4_limslope_tide2d_20260418_slurm256`
- `westpac_v43_v27style_min3000_tide2d_20260419_rerun_slurm256`
- `westpac_v43_v27style_min3000_tide30d_256c_20260418`
- `westpac_v44_v27style_min2000_tide30d_256c_20260418`
- `westpac_v45_v27style_min1000_tide2d_20260418_slurm256`
- `westpac_v45_v27style_min1000_tide2d_20260419_rerun_slurm256`
- `westpac_v45_v27style_min1000_tide30d_256c_20260419_extparams`

### cancelled_or_partial

- `westpac_v27_baseline_auto2_saola_full_20260418_slurm256`
  - 用户改回 tide-only 目标后主动停止
- `westpac_v27_baseline_auto2_tide30d_512c_20260418`
  - 用户切回 `256 core` 口径后主动停止
- `westpac_v43_v27style_min3000_tide2d_20260418_slurm256`
  - 为提级到 `30 d` 版本主动停止
- `westpac_v44_v27style_min2000_tide2d_20260418_slurm256`
  - 为提级到 `30 d` 版本主动停止
