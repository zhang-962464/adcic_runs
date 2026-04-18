# 潮汐调和常数工作流

当前仓库使用公开的 HAMTIDE 数据集生成 ADCIRC 开边界节点上的潮汐调和常数。

## 数据源

- 数据集：HAMTIDE 11a
- 提供方：ICDC / University of Hamburg
- 下载入口：`ftp://ftp-icdc.cen.uni-hamburg.de/hamtide/`
- 当前默认使用分潮：`M2 S2 N2 K2 K1 O1 P1 Q1`
- `2N2` 已下载，可作为扩展分潮保留，但默认不进入 `fort.15` 自动生成链，因为当前 `tide_fac.exe` 输出中不包含它。

## 本仓库中的流程

1. 下载原始 netCDF 分潮文件到 `data/hamtide/raw/`
2. 从 `fort.14` 读取开边界节点
3. 对每个开边界节点，在 HAMTIDE 规则经纬网格上对复数潮位分量 `RE/IM` 做插值
4. 输出每个边界节点、每个分潮的：
   - 实部 `re_cm`
   - 虚部 `im_cm`
   - 振幅 `amplitude_m`
   - 相位 `phase_deg`

## 命令

下载 HAMTIDE：

```bash
./scripts/download_hamtide.sh
```

生成某个案例的开边界潮汐常数表：

```bash
conda run --no-capture-output -n nmp python scripts/extract_hamtide_boundary.py \
  --fort14 westpac_test_open_boundary/fort.14 \
  --hamtide-dir data/hamtide/raw \
  --output-csv data/hamtide/processed/westpac_test_open_boundary_hamtide.csv
```

基于模板 `fort.15` 和指定起报时间，生成带潮汐边界段的 `fort.15`：

```bash
conda run --no-capture-output -n nmp python scripts/build_tidal_fort15.py \
  --template-fort15 westpac_test_open_boundary/fort.15 \
  --tidal-csv data/hamtide/processed/westpac_test_open_boundary_hamtide.csv \
  --output-fort15 westpac_test_open_boundary/fort.15.tidal_template_2020010100 \
  --start-datetime 2020-01-01T00:00:00Z \
  --tide-fac-exe scripts/tide_fac.exe
```

## 输出说明

输出 CSV 是中间成果，不会直接改写现有 `fort.15`。这样做有两个原因：

- 当前案例还没有稳定的潮汐边界模板段，直接自动改 `fort.15` 风险较高。
- 后续如果切换网格、开边界或分潮集合，只需要重跑脚本即可。

后续需要做的事：

- 选择具体历史台风事件，并给出起报时间和模拟时长
- 将台风轨迹转换为 ADCIRC 可读的气象强迫
- 视需要调整 `fort.15` 中 `NTIP/NWS/NRAMP/输出控制`
- 用潮位站或再分析资料验证主要分潮
