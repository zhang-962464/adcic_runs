# ADCIRC 历史运行归档（2026-04-17）

本文档用于把当前仓库里已经做过的 ADCIRC 工作压缩成一份可接手、可追溯、可复用的状态摘要。
目标不是重复 `handoff.md` 的全部过程记录，而是给后续执行者一个明确判断：

- 哪些目录已经证明可用
- 哪些目录只是历史调试分支
- 哪些脚本和结果值得保留
- 新网格到来后应该从哪里接着做

更新说明：

- `2026-04-18` 至 `2026-04-19` 新产生的一批西太平洋网格迭代目录，已另行归档到 `archive/runs/westpac_mesh_iteration_20260418_20260419/`。
- 这批新增归档的摘要请同时参考 `docs/run_archive_20260418_20260419.md`。
- 对应的完整交接全文见 `archive/docs/handoff_full_20260419.md`。

注：`2026-04-17` 清理后，历史运行目录已统一迁入 `archive/`。
除非另行说明，本文中提到的历史运行目录默认位于：

- `archive/runs/`
- 历史图件在 `archive/results/figures/`
- 历史日志在 `archive/logs/root_slurm/`
- 历史详细交接在 `archive/docs/handoff_full_20260417.md`

## 1. 当前仓库定位

截至 `2026-04-17`，本仓库建议明确为：

- `ADCIRC` 运行、验证和结果整理仓库
- 接收外部提供的较成熟网格后，直接开展 `tide-only` 与 `storm` 测试
- 保留 `OceanMesh2D / MATLAB` 的历史核查记录，但不把它们作为当前主执行链的一部分

这意味着后续主线默认是：

- 新网格在仓库外生成或由用户提供
- 仓库内只做 `fort.14/fort.13/fort.15/fort.22` 组织、运行、排错、验证和归档

## 2. 已验证可复用资产

下表是当前最值得保留的结果和模板。

| 类型 | 目录 | 当前状态 | 建议用途 |
| --- | --- | --- | --- |
| 西太平洋开边界测试模板 | `westpac_test_open_boundary/` | 可读、可预处理 | 开边界结构、潮汐边界脚本联调、小规模冒烟 |
| 西太平洋 30 天潮汐稳定基线 | `westpac_long_30d_256c_20260416/` | 已完整跑通 | 新西太平洋网格的长时序 `tide-only` 参考模板 |
| 西太平洋 30 天历史稳定基线 | `westpac_long_30d_512c/` | 历史稳定参考 | 对照旧稳定配置，不建议直接覆盖 |
| Doksuri 短窗风暴潮成功案例 | `events/2023/doksuri_2023201N13134_exec_1p5d_20260416/` | 已完成 | 站点结果提取、残差计算、事件目录结构示例 |
| Doksuri 更长稳定真实风场案例 | `events/2023/doksuri_2023201N13134_exec_2p97d_northdeep_20260417/` | 已完成 | 当前西太平洋真实风场最长已验证稳定窗口，后续若回到 Doksuri，优先从这里接续 |
| Saola 峰值窗真实风场案例 | `events/2023/saola_2023234N18128_exec_hkpeak_2p5d_20260417/` | 已完成 | 完整风暴潮窗口结果、站点峰值和残余增水示例 |
| Saola 峰值窗 tide-only 配对案例 | `events/2023/saola_2023234N18128_tide_hkpeak_2p5d_20260417/` | 已完成 | 与对应风暴案例配对扣潮 |
| India 基础案例 | `india/adcirc/` | 可作为输入基底，但长时序仍未稳定闭环 | 仅保留为历史基底和 QC 参考，不作为当前优先主线 |

## 3. 已确认产出的关键结果

这些结果已经可以直接被后续分析或展示复用。

### 3.1 Saola 香港峰值影响窗

目录：

- `events/2023/saola_2023234N18128_exec_hkpeak_2p5d_20260417/`
- `events/2023/saola_2023234N18128_tide_hkpeak_2p5d_20260417/`

已确认产物：

- `fort.61`
- `fort.63`
- `maxele.63`
- `station_water_levels.csv`
- `station_water_level_summary.tsv`
- `storm_surge_residual.csv`
- `storm_surge_residual_summary.tsv`

已记录结果：

- 香港站总水位峰值：`0.948058 m`
- 香港站残余风暴潮峰值：`0.781239 m`

### 3.2 Doksuri 短窗和稳定长窗

目录：

- `events/2023/doksuri_2023201N13134_exec_1p5d_20260416/`
- `events/2023/doksuri_2023201N13134_exec_2p97d_northdeep_20260417/`

已确认情况：

- `1.5 d` 案例已产出站点总水位与残差摘要
- `2.97 d northdeep` 案例已稳定完成并生成 `fort.61`、`fort.63`、`maxele.63`

建议定位：

- 若要复用已有风暴潮后处理链，先看 `1.5 d`
- 若要复用当前最稳的西太平洋真实风场长窗，先看 `2.97 d northdeep`

## 4. 历史调试链归档结论

下列目录保留，但默认视为历史调试分支，不建议直接继续叠加修改。

### 4.1 Doksuri `fullfix_*` 与 `seg*` 续跑链

涉及目录包括：

- `events/2023/doksuri_2023201N13134_fullfix_*`
- `events/2023/doksuri_2023201N13134_segA_*`
- `events/2023/doksuri_2023201N13134_segB_*`
- `events/2023/doksuri_2023201N13134_segC_*`

归档原因：

- 这些目录对定位爆点有价值，但不是当前最干净的继续起点
- `segA -> segB` 历史上出现过跨不同 `fort.14` bathymetry 热启动的问题
- `endcapfix` 分支主要用于验证边界端点修补思路，不应在未复核网格一致性的前提下继续串接

执行规则：

- 只把它们当作失败机理和参数试验记录
- 如需恢复续跑，必须先确认热启动前后 `fort.14` 完全一致

### 4.2 India `localbathyfix*` 修补链

涉及目录包括：

- `india/adcirc_tide6d_256c_node92_localbathyfix1_20260417/`
- `india/adcirc_tide6d_256c_node92_localbathyfix2_20260417/`
- `india/adcirc_tide6d_256c_node92_localbathyfix3_20260417/`
- `india/adcirc_tide6d_256c_node92_localbathyfix4_20260417/`

归档原因：

- 这一串目录明确了 India 网格失稳区的大致空间范围
- 但截至当前仍没有跑满长时序，因此不应被误认为“已修好网格”
- 后续如果用户提供新网格，建议直接切到新网格，不再在这一串旧修补目录上继续累计补丁

### 4.3 MATLAB / OceanMesh2D 探索

涉及目录包括：

- `tools/OceanMesh2D/`

归档原因：

- 当前机器已核查到缺少 MATLAB 本体和 license 入口
- 用户当前决策已转向“这里主要用于跑 ADCIRC”
- 因此这部分只保留为历史记录，不进入当前执行主线

## 5. 值得保留的工具链

后续接到新网格后，优先复用下列脚本，不要重复造轮子。

| 脚本 | 用途 |
| --- | --- |
| `scripts/check_fort14_mesh.py` | 网格边界覆盖、外边界一致性、深度跳变、面积比检查 |
| `scripts/extract_hamtide_boundary.py` | 从 HAMTIDE 提取开边界调和常数 |
| `scripts/build_tidal_fort15.py` | 生成事件或基线 `fort.15` |
| `scripts/extract_fort15_tidal_boundary.py` | 从外部案例导入已有潮汐边界 |
| `scripts/scaffold_ibtracs_event_case.py` | 事件目录脚手架生成 |
| `scripts/smooth_fort14_local_bathy.py` | 局部水深平滑修补 |
| `scripts/summarize_fort61_stations.py` | 站点水位与残差整理 |

## 6. 新网格到来后的推荐起点

若用户后续提供一张更好的网格，推荐起点不是历史失败目录，而是下面这套组合：

- 目录模板：
  - 西太平洋长时序潮汐参考：`archive/runs/westpac_long_30d_256c_20260416/`
  - 小规模开边界测试参考：`archive/runs/westpac_test_open_boundary/`
- 结果模板：
  - 站点/残差输出参考：`archive/runs/events/2023/doksuri_2023201N13134_exec_1p5d_20260416/`
  - 成功风暴窗参考：`archive/runs/events/2023/saola_2023234N18128_exec_hkpeak_2p5d_20260417/`

推荐策略：

1. 先把新网格落成一个干净的 `tide-only` 基线目录。
2. 先做短窗 `tide-only` 冒烟，再做长窗 `tide-only` 稳定性确认。
3. 只有 `tide-only` 通过后，才在同一张 `fort.14` 上叠加风场事件。
4. 所有新的 storm 续跑都必须保持同一张 `fort.14`，禁止跨网格热启动。

## 7. 当前归档后的明确主张

截至本次整理，后续工作建议按下面的原则执行：

- 本仓库默认只负责 `ADCIRC` 运行与验证
- 新网格默认由外部生成后再导入本仓库
- 优先复用已验证的脚本和模板目录
- 历史失败分支保留用于排错参考，不作为新的默认起点
- 每一轮新网格测试完成后，都要同步更新 `handoff.md` 和本归档文档
