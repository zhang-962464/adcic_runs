# Handoff

## 2026-04-18 GitHub MCP 当前已可用

- 本次目标：
  - 确认当前会话中的 GitHub MCP 是否已经配置完成并可实际调用。
- 实际修改文件：
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
- 已完成验证：
  - `codex mcp list`
    - 当前 `github` MCP 处于 `enabled` 状态
    - `Url = https://api.githubcopilot.com/mcp`
    - `Bearer Token Env Var = GITHUB_PERSONAL_ACCESS_TOKEN`
  - `codex mcp get github`
    - 已确认 `transport = streamable_http`
    - 已确认 `http_headers` 仍为：
      - `X-MCP-Readonly`
      - `X-MCP-Toolsets`
  - 当前 shell 已注入 `GITHUB_PERSONAL_ACCESS_TOKEN`
  - 在本会话中直接调用 GitHub MCP 工具：
    - `mcp__github__.get_me`
    - 返回成功，已确认当前认证账号为 `zhang-962464`
- 当前判断：
  - GitHub MCP 不仅完成了配置，而且在当前会话里已经能实际工作。
  - 先前 handoff 中“PAT 无效”的结论已不再适用于当前会话；更可能是当时使用的是旧 token，或当时启动 Codex 的环境未正确注入最新 token。
- 建议下一步：
  1. 继续直接使用当前 GitHub MCP 做仓库、PR、issue 等只读操作。
  2. 若后续再次失效，优先检查启动 Codex 的 shell 是否仍注入了最新的 `GITHUB_PERSONAL_ACCESS_TOKEN`。

## 2026-04-18 GitHub MCP 已切换到官方远程配置，但当前 PAT 无效

- 本次目标：
  - 在用户重启 Codex 后重新验证 GitHub MCP，并继续把接入方案调整到可被当前 Codex 正确识别的配置。
- 实际修改文件：
  - [`/beegfs/home/zhangxianghao/.codex/config.toml`](/beegfs/home/zhangxianghao/.codex/config.toml)
    - 将 `github` MCP 从本地 Docker `stdio` launcher 改为 GitHub 官方远程 MCP：
      - `url = "https://api.githubcopilot.com/mcp"`
      - `bearer_token_env_var = "GITHUB_PERSONAL_ACCESS_TOKEN"`
      - `http_headers = { "X-MCP-Readonly" = "true", "X-MCP-Toolsets" = "default" }`
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
- 已完成验证：
  - `codex mcp list`
    - 当前 `github` 已被 Codex 识别为远程 MCP：
      - `Url = https://api.githubcopilot.com/mcp`
      - `Bearer Token Env Var = GITHUB_PERSONAL_ACCESS_TOKEN`
  - `codex mcp get github`
    - 已确认 `transport = streamable_http`
    - 已确认 `http_headers` 被 Codex 正确读取：
      - `X-MCP-Readonly`
      - `X-MCP-Toolsets`
  - `curl https://api.githubcopilot.com/.well-known/oauth-protected-resource/mcp`
    - 返回 `200`
    - 说明远程 GitHub MCP 资源元数据端点可达
  - 用当前环境变量 `GITHUB_PERSONAL_ACCESS_TOKEN` 直接请求 GitHub 远程 MCP：
    - `POST https://api.githubcopilot.com/mcp`
    - 返回 `401`
    - `www-authenticate: Bearer error="invalid_token", error_description="Token is not authorized"`
  - 用同一 token 直接请求 GitHub REST API：
    - `GET https://api.github.com/user`
    - `GET https://api.github.com/user/repos?per_page=1&sort=updated`
    - 两者都返回 `401 Bad credentials`
  - 已做不泄露明文的 token 形态检查：
    - 前缀形态为 `github_pat`
    - 长度 `186`
    - 未发现空白、引号、CR/LF 或非 ASCII 字符
- 当前判断：
  - 本轮阻塞点已经不在 Codex 配置，也不在 Docker。
  - 当前会话里注入的 `GITHUB_PERSONAL_ACCESS_TOKEN` 虽然格式像 GitHub fine-grained PAT，但被 GitHub API 明确判定为无效或不可用，因此 GitHub MCP 无法完成初始化。
  - 之前本地 Docker `stdio` 方案另外还存在兼容性问题：
    - 容器启动后会输出 `GitHub MCP Server running on stdio`
    - 且对 `Content-Length` framing 的手动初始化探测返回解析错误
    - 因此当前对 Codex 更稳妥的路径仍是官方远程 HTTP MCP。
- 未解决问题 / 风险：
  - GitHub MCP 在当前会话中仍不可用，根因是当前 PAT 无效，而不是配置缺失。
  - 旧的 launcher script [`/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh`](/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh) 仍保留在磁盘上，但当前 `config.toml` 已不再使用它。
- 建议下一步：
  1. 重新生成或重新确认一个可用的 GitHub PAT。
  2. 在启动 Codex 的同一个 shell 里重新执行：
     - `export GITHUB_PERSONAL_ACCESS_TOKEN=...`
  3. 从该 shell 再次重启 Codex。
  4. 重启后先验证：
     - `curl -H "Authorization: Bearer $GITHUB_PERSONAL_ACCESS_TOKEN" https://api.github.com/user`
     预期不再是 `401 Bad credentials`
  5. 然后在 Codex 里再看 `github` MCP 是否成功加载。

## 2026-04-18 GitHub MCP 已写入真实配置，待重启生效

- 本次目标：
  - 在用户已于本机 shell 设置 `GITHUB_PERSONAL_ACCESS_TOKEN` 后，把 GitHub MCP 的真实配置写入 Codex 配置文件，完成最后的本地接入准备。
- 实际修改文件：
  - [`/beegfs/home/zhangxianghao/.codex/config.toml`](/beegfs/home/zhangxianghao/.codex/config.toml)
    - 追加：
      - `[mcp_servers.github]`
      - `[mcp_servers.github.env]`
    - 当前配置使用：
      - launcher script [`/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh`](/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh)
      - `GITHUB_READ_ONLY = "1"`
      - `GITHUB_TOOLSETS = "default"`
- 已完成验证：
  - 当前 `config.toml` 中尚不存在重复的 `github` MCP 段落，已成功追加。
  - 已人工确认写入后的关键段落为：
    - `[mcp_servers.github]`
    - `command = "/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh"`
    - `[mcp_servers.github.env]`
    - `GITHUB_READ_ONLY = "1"`
    - `GITHUB_TOOLSETS = "default"`
  - 当前默认 Python 为 `3.9.19`，本机缺少：
    - 标准库 `tomllib`
    - 第三方模块 `toml`
    - 因此本轮未完成自动 TOML 语法解析，只完成了落盘与内容核对。
- 当前判断：
  - 配置文件层面的接入已完成。
  - 由于当前 Codex 会话不是从用户刚设置 PAT 的 shell 启动，因此本会话无法直接看到该环境变量；GitHub MCP 是否真正带 PAT 启动，要在用户从同一 shell 重启 Codex 后验证。
- 建议下一步：
  1. 在已设置 PAT 的同一个 shell 中重启 Codex。
  2. 重启后确认 GitHub MCP 出现在可用 MCP 列表中。
  3. 先做只读验证，再考虑是否取消 `GITHUB_READ_ONLY = "1"`。

## 2026-04-18 Docker 已就绪，GitHub MCP 改为无 PAT 落盘方案

- 本次目标：
  - 在 Docker 已安装但当前登录会话尚未刷新 `docker` 组权限的前提下，把 GitHub MCP 的本地接入方式整理成可直接启用、且不把 GitHub PAT 写入配置文件的方案。
- 实际修改文件：
  - [`/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh`](/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh)
    - 新建
    - 功能：
      - 检查 `docker` 是否存在
      - 检查 `GITHUB_PERSONAL_ACCESS_TOKEN` 是否由外部 shell 注入
      - 优先尝试直接 `docker run`
      - 若当前会话仍没有 docker socket 权限，则自动回退到 `sg docker -c 'docker run ...'`
      - 默认：
        - `GITHUB_READ_ONLY=1`
        - `GITHUB_TOOLSETS=default`
  - [`docs/github_mcp_setup.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/github_mcp_setup.md)
    - 更新
    - 现在推荐使用 launcher script + shell 环境变量，而不是把 PAT 直接写进 `~/.codex/config.toml`
- 已完成验证：
  - `docker --version` 正常：
    - `Docker version 29.4.0, build 9d7ad9f`
  - 当前登录会话仍未刷新组权限：
    - `id && groups` 仅显示 `hpcusers`
    - `getent group docker` 已确认用户 `zhangxianghao` 在 `docker` 组内
    - 直接 `docker info` 仍报：
      - `permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`
  - 已确认 `sg docker -c` 可以继承环境变量：
    - `FOO=bar GITHUB_READ_ONLY=1 GITHUB_TOOLSETS=default sg docker -c 'printf ...'`
    - 输出为 `bar|1|default`
- 当前判断：
  - Docker 已安装完成，且 daemon/socket 侧已就绪。
  - 阻塞点不再是 Docker 本身，而是：
    - 当前 shell 会话的补充组未刷新
    - 以及 GitHub PAT 尚未准备/注入运行环境
  - 因此最稳妥的接法是：
    - 先保留 `config.toml` 未激活的状态
    - 用 launcher script 吃掉 `docker` / `sg docker` 差异
    - 等 PAT 准备好后再把 `[mcp_servers.github]` 追加到真实配置里
- 建议下一步：
  1. 在启动 Codex 的 shell 里执行：
     - `export GITHUB_PERSONAL_ACCESS_TOKEN=...`
  2. 把文档中的 `[mcp_servers.github]` 片段追加进：
     - [`/beegfs/home/zhangxianghao/.codex/config.toml`](/beegfs/home/zhangxianghao/.codex/config.toml)
  3. 重启 Codex。
  4. 等下次重新登录后，launcher script 会自动优先走 plain `docker`，不需要再改配置。

## 2026-04-18 GitHub MCP 前置配置文档已补齐

- 本次目标：
  - 在 Docker 尚未安装完成前，先把 GitHub MCP 接入所需的配置方案和实施步骤整理成仓库内文档，便于后续直接落地。
- 实际修改文件：
  - [`docs/github_mcp_setup.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/github_mcp_setup.md)
    - 新建
    - 内容包括：
      - 当前 Codex MCP 配置落点：
        - `/beegfs/home/zhangxianghao/.codex/config.toml`
      - 当前环境事实：
        - 已有本地 `stdio` 型 MCP server
        - 暂无 `docker`
        - 暂无 GitHub PAT
      - GitHub MCP 的推荐第一阶段策略：
        - 私有仓库
        - 最小 PAT 权限
        - `read-only` 模式启动
      - 可直接粘贴到 `config.toml` 的 GitHub MCP 示例片段
      - Docker 就绪后的验证顺序
      - Docker 安装期间可并行推进的仓库配置项
- 已完成验证：
  - 已确认当前 Codex MCP 配置文件为：
    - [`/beegfs/home/zhangxianghao/.codex/config.toml`](/beegfs/home/zhangxianghao/.codex/config.toml)
  - 已确认当前环境：
    - `docker` 未安装
    - `go` 未安装
    - 现有 MCP server 仅有 `memory-keeper`
- 当前判断：
  - Docker 安装完成前，不应直接修改真实 `~/.codex/config.toml` 去接 GitHub MCP。
  - 更稳妥的路线是先准备文档、PAT 策略和 GitHub 仓库，再在 Docker 到位后一次性接入。
- 建议下一步：
  1. 用户创建 GitHub 私有仓库。
  2. 用户准备 GitHub PAT。
  3. 继续并行完成本地 git 首次提交与远端 `origin` 配置。
  4. Docker 到位后，再按 [`docs/github_mcp_setup.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/github_mcp_setup.md) 修改 `~/.codex/config.toml` 并重启 Codex。

## 2026-04-18 本地 Git 仓库已初始化

- 本次目标：
  - 把当前项目整理成可用的本地 `git` 仓库，为后续上传 GitHub 做准备，同时避免把大数据和运行产物误纳入版本控制。
- 实际修改文件：
  - [`.gitignore`](/beegfs/home/zhangxianghao/work/adcirc_runs/.gitignore)
    - 新建
    - 当前策略：
      - 忽略 `archive/`、`logs/`、根目录运行案例目录 `westpac_*/`
      - 忽略大数据目录与大文件：
        - `data/SRTM15+.nc`
        - `data/era5/`
        - `data/hamtide/`
        - `data/mesh_qc/`
        - `data/restored_cases/`
        - `data/tidal_import/`
        - `data/uhslc/`
      - 忽略 `data/test_mesh/` 中绝大部分生成产物，仅保留：
        - [`data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.13`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.13)
        - [`data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.14)
        - [`data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.15`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.15)
      - 保留小型港口输入：
        - [`data/port/westpac/WestPacific_Top100_Buffer_20km.shp`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/port/westpac/WestPacific_Top100_Buffer_20km.shp) 及配套文件
      - 忽略 ADCIRC 运行产物：
        - `PE*/`
        - `partmesh.txt`
        - `metis_graph.txt`
        - `fort.16`
        - `fort.63/64/67/68/69/71/72/73/74/80/81`
        - `padcirc.log`
        - `adcprep_step*.log`
        - `driver_run.log`
      - 忽略工具构建/二进制产物：
        - `tools/adcirc56_local_gnu/`
        - `tools/aswip_build/`
        - `tools/oceanmesh/.git/`
        - `tools/oceanmesh/datasets/`
        - `tools/oceanmesh/oceanmesh.egg-info/`
        - `tools/oceanmesh/*.so`
        - `tools/oceanmesh/oceanmesh/geometry/*.so`
- 已完成验证：
  - 已在仓库根目录执行：
    - `git init -b main`
  - 当前仓库已成为本地 git repo：
    - [`.git/`](/beegfs/home/zhangxianghao/work/adcirc_runs/.git)
  - 当前未设置本地/全局提交身份：
    - `git config --get user.name` 为空
    - `git config --get user.email` 为空
  - 经过当前 `.gitignore` 过滤后，待跟踪文件约 `210` 个，其中大头在：
    - `tools/` 约 `172`
    - `scripts/` 约 `20`
    - `data/` 约 `8`
- 当前判断：
  - 本地 git 初始化已经完成，后续可以直接开始选择文件、分批提交。
  - 当前最大的版本化决策不是“要不要 git”，而是“`tools/` 下的 vendored 源码是否全部纳入主仓库，还是后面改成子模块/外部依赖”。
- 建议下一步：
  1. 先确定是否保留 `tools/OceanMesh2D/`、`tools/oceanmesh/`、`tools/aswip_src/` 进主仓库。
  2. 配置提交身份：
     - `git config user.name "..."`  
     - `git config user.email "..."`  
  3. 然后做第一次提交，再决定是否添加 GitHub 远端。

## 2026-04-18 14:08 用户要求重开 100 次迭代 mesh 任务

- 本次目标：
  - 按用户要求重新启动两条纯 shoreline 方案的 Python `oceanmesh` 任务，并把 `max_iter` 提高到 `100`：
    - `shore2km`
    - `shore1km`
- 实际处理：
  - 已停止旧的 `shore1km` 25 次迭代任务：
    - 原 driver PID `2237855`
    - 原 mesh worker PID `2237858`
  - 未覆盖既有诊断目录，而是新开独立 rerun 目录：
    - [`data/test_mesh/shore2km_iter100_20260418_rerun/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/shore2km_iter100_20260418_rerun)
    - [`data/test_mesh/shore1km_iter100_20260418_rerun/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/shore1km_iter100_20260418_rerun)
  - 启动命令均直接调用最新版 [`scripts/generate_westpac_port_mesh.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/generate_westpac_port_mesh.py)，参数固定为：
    - `lon=99-143`
    - `lat=4.5-44`
    - `max-edge-km=60`
    - `distance-coarsen=2`
    - `disable-feature-sizing`
    - `laplacian-iters=8`
    - `max-iter=100`
- 当前状态：
  - 两条新任务都已启动，日志路径：
    - [`data/test_mesh/shore2km_iter100_20260418_rerun/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/shore2km_iter100_20260418_rerun/generate.log)
    - [`data/test_mesh/shore1km_iter100_20260418_rerun/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/shore1km_iter100_20260418_rerun/generate.log)
  - 截至 2026-04-18 14:08 +0800，两者都已进入：
    - `Building shoreline and sizing functions`
    - `Building a distance sizing function...`
  - 尚未进入 `Commencing mesh generation`，因此还没有新的 iteration 号可报。
- 风险 / 说明：
  - 旧的 `port1km_shore2km`、`polygon_matlab 1km/2km`、`point 3km/6km` 任务仍在后台运行。
  - 若后续需要把机器负载集中到这两条 `iter100` 任务，可以再按优先级停掉其余 mesh 进程。

## 2026-04-18 13:56 shore2km 后处理已修复并已启动 tide-only

- 本次目标：
  - 修复 [`data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/generate.log) 中的后处理报错，并把 `shore2km` 从 `fort.14.zero_bathy` 推进到 `ADCIRC tide-only` 试跑。
- 实际修改文件：
  - [`scripts/generate_westpac_port_mesh.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/generate_westpac_port_mesh.py)
    - 新增 `--mesh-archive`，允许直接从已生成的 `mesh_clean.npz` 恢复边界与 `fort.14`，避免为修后处理而重跑数小时网格迭代
    - 修复外边界分类中的环形 wrap-around 切片 bug
    - 将 degree-4 非流形边界节点的修复从“仅复制边界图节点”改为“真实拆分网格拓扑中的单元连接”
    - 新增仅删除未使用点的轻量清理，避免 `oceanmesh.fix_mesh()` 把重复坐标节点重新合并，导致非流形拓扑复发
  - [`scripts/run_westpac_port_refine_compare.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/run_westpac_port_refine_compare.py)
    - 新增 `sync_fort13_node_count()`
    - 在 `tide` / `storm` case 复制模板 `fort.13` 后，自动把第二行节点数同步为新 `fort.14` 的节点数，避免 `adcprep step 2` 因 `unit 13` 与 `unit 14` 节点数不一致而失败
- 已完成验证：
  - `python -m py_compile scripts/generate_westpac_port_mesh.py`
  - `python -m py_compile scripts/run_westpac_port_refine_compare.py`
  - `shore2km` 恢复后输出：
    - [`summary.json`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/summary.json)
    - [`fort.14.zero_bathy`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/fort.14.zero_bathy)
  - `zero_bathy` 质检：
    - [`mesh_check_recovered_v4/summary.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/mesh_check_recovered_v4/summary.md)
    - 关键结果：
      - `Boundary edges not on exterior = 0`
      - `Exterior edges not covered by any boundary chain = 0`
  - bathy 插值：
    - [`interpolate_bathy.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/interpolate_bathy.log)
    - 已生成 [`fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/fort.14)
  - bathy 网格质检：
    - [`mesh_check_bathy_v1/summary.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/mesh_check_bathy_v1/summary.md)
    - 关键结果：
      - `Boundary edges not on exterior = 0`
      - `Exterior edges not covered by any boundary chain = 0`
      - `Extreme depth-jump edges = 1348`
  - 基准对照：
    - [`data/test_mesh/baseline_mesh_check_20260418/summary.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/baseline_mesh_check_20260418/summary.md)
    - 基准 `westpac_v27_baseline_auto2_tide2d_20260418/fort.14` 的 `Extreme depth-jump edges = 1344`
    - 说明 `shore2km` bathy 深度跳变数量级与当前稳定基准接近，不构成新的异常信号
- 新增运行目录：
  - [`westpac_v27_shore2km_tide2d_20260418_parallel23_test/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_shore2km_tide2d_20260418_parallel23_test)
    - 已完成：
      - `fort.13` / `run_adcirc.sh` 模板复制
      - `fort.14` 替换为修复后的 `shore2km` bathy 网格
      - `hamtide_boundary.csv`
      - `fort.15`
      - `bash -n run_adcirc.sh`
    - 已启动：
      - `./run_adcirc.sh 64 /beegfs/home/zhangxianghao/apprepo/adcirc/app/bin`
      - 启动后已生成：
        - `driver_run.log`
        - `adcprep_step1.log`
        - `adcprep_step2.log`
        - `fort.16`
        - `PE0000`-`PE0063`
      - 首次重启时已修复：
        - `fort.13` 模板节点数从 `83639` 改为新网格的 `178903`
      - 当前进度：
        - 运行已结束，详见 [`padcirc.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_shore2km_tide2d_20260418_parallel23_test/padcirc.log)
        - 关键结果：
          - 最后推进到 `34.38% COMPLETE`
          - `WarnElev = 96`
          - `ErrorElev = 1`
          - 在 `TIME STEP = 29901` 触发 `Elevation.gt.ErrorElev`
      - 关键放大量节点：
        - `ELMAX` 节点 `137473`
          - 坐标约 `(126.6757868852, 4.5783252027)`
          - 深度约 `1113.6153 m`
        - `SPEEDMAX` 节点 `39169`
          - 坐标约 `(126.7142124064, 4.5556688930)`
          - 深度约 `189.1291 m`
          - 位于 `open boundary 2`
- 当前判断：
  - `shore2km/generate.log` 的原始失败不是迭代次数不足，而是网格生成完成后的边界重建 bug。
  - 该 bug 已修复到可生成结构一致的 `fort.14`。
  - 但修复后的 `shore2km` 在不带港口加密的前提下，`tide-only` 仍然会于 `34.38%` 左右在南侧开边界附近触发 `WarnElev/ErrorElev`。
  - 因而“港口局部加密是唯一炸解原因”这一假设已被削弱；至少对于当前 Python 生成链路，`shoreline 2 km` 本身也存在不稳定性。
- 未解决问题 / 风险：
  - `shore1km`、`polygon_matlab 1km/2km`、`point 3km/6km` 三个 mesh 任务仍在运行，且它们是旧进程，完成后若卡在相同后处理点，需要用新的 `--mesh-archive` 恢复。
  - `shore2km` 的 `tide-only` 已确认失败，后续若要继续这条线，应优先排查开边界附近的边界/潮汐 forcing/局部网格质量，而不是继续直接接 storm。
- 建议下一步：
  1. 优先等待 `point 3km / shore 6km` 与 `polygon_matlab 1km / shore 2km` 完成，以判断“更粗点加密”和“旧 MATLAB 港口多边形加密”哪条线更接近可稳定解。
  2. `shore2km` 若继续排查，应围绕 `(126.7E, 4.56N)` 一带开边界邻近区域做局部网格/边界强迫诊断。
  3. 其余正在跑的网格任务一旦结束，优先用新脚本恢复而不是整套重跑。

## 2026-04-18 西太平洋港口加密三方案 compare 已启动

- 本次目标：
  - 用 Python 版 `oceanmesh` 对比三种 West Pacific 网格尺寸方案，并继续接 `ADCIRC` 的 `tide-only` 与 `Saola HK peak 2.5 d` 风暴潮测试：
    - `port 1 km + shoreline 2 km`
    - `shoreline 1 km`
    - `shoreline 2 km`
  - 用户补充的生成范围固定为：
    - `lon = 99-143`
    - `lat = 4.5-44`
  - 开海区最大目标边长按用户要求改为约 `60 km`
    - 当前在脚本里按 `60 / 111 ≈ 0.54054 deg` 近似处理
- 实际修改文件：
  - [`scripts/generate_westpac_port_mesh.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/generate_westpac_port_mesh.py)
    - 新建
    - 功能：
      - 从 [`data/port/westpac/WestPacific_Top100_Buffer_20km.shp`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/port/westpac/WestPacific_Top100_Buffer_20km.shp) 的 `Longitude/Latitude` 字段重建 `EPSG:4326` 港口点
      - 生成 Python `oceanmesh` 网格
      - 基于 [`data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.14) 重建 `fort.14` 边界尾部
      - 输出 `fort.14.zero_bathy` 与 `summary.json`
      - 2026-04-18 12:10 +0800 追加：
        - 打开 `oceanmesh` 内部 `INFO` 日志输出，便于观测 `shoreline`、`sizing` 与后续网格迭代进度
      - 2026-04-18 12:45 +0800 追加：
        - 新增 `--port-refine-mode point|polygon_matlab`
        - `polygon_matlab` 模式按旧 MATLAB 方案在规则尺度场上叠加港口多边形 buffer refine
        - 新增港口多边形重建输出 `port_polygons_wgs84.geojson`
  - [`scripts/run_westpac_port_refine_compare.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/run_westpac_port_refine_compare.py)
    - 新建
    - 功能：
      - 串联三方案的网格生成、`SRTM15+` bathy 插值、`fort.14` QC、潮汐边界重建、`tide-only`、`storm` 运行与 `md` 汇总
      - 2026-04-18 12:10 +0800 追加：
        - 新增 `--scheme-key`，允许按单方案独立启动 driver，用于并行推进三套方案
      - 2026-04-18 12:41 +0800 追加：
        - `mesh-max-iter` 默认值改为 `50`
        - 新增可覆盖单方案参数：
          - `--scheme-key-override`
          - `--scheme-label-override`
          - `--shoreline-edge-km-override`
          - `--port-edge-km-override`
        - 新增 mesh 透传参数：
          - `--port-refine-mode`
          - `--port-grade`
          - `--shoreline-minimum-area-mult`
    - 当前默认夜间配置：
      - `distance sizing only`
      - `feature sizing disabled`
      - `distance_coarsen = 2`
      - `mesh max_iter = 25`
      - `laplacian_iters = 8`
      - `ADCIRC nproc = 64`
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
  - `data/test_mesh/` 清理：
    - 删除废弃空目录 `data/test_mesh/tmp_shore2km_20260418/`
    - 删除废弃失败启动目录 `data/test_mesh/port_refine_compare_20260418_parallel23/`
- 已完成验证：
  - `python -m py_compile scripts/generate_westpac_port_mesh.py`
  - `python -m py_compile scripts/run_westpac_port_refine_compare.py`
  - 港口源数据复核：
    - 原始 `geometry` CRS/坐标不适合直接作为西太平洋 refine 输入
    - 当前已改为依赖其属性字段 `Longitude/Latitude` 重建港口点
  - 当前正式 compare 驱动已启动：
    - 驱动 PID：
      - `2167173`
    - 当前 worker PID：
      - `2167174`
    - 当前阶段：
      - 第一套 `port1km_shore2km` 已完成港口点重建并进入 `oceanmesh.generate_mesh`
  - 2026-04-18 12:11 +0800 起，按用户要求改为三套并发推进：
    - 保留原始 `port1km_shore2km` 任务继续运行：
      - driver PID `2167173`
      - mesh worker PID `2167174`
      - 目录：
        - [`data/test_mesh/port_refine_compare_20260418/port1km_shore2km/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418/port1km_shore2km)
    - 新增 `shore2km` 独立 driver：
      - driver PID `2237468`
      - mesh worker PID `2237469`
      - 目录：
        - [`data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km)
      - 生成日志：
        - [`data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/generate.log)
    - 新增 `shore1km` 独立 driver：
      - driver PID `2237855`
      - mesh worker PID `2237858`
      - 目录：
        - [`data/test_mesh/port_refine_compare_20260418_parallel23_test/shore1km/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore1km)
      - 生成日志：
        - [`data/test_mesh/port_refine_compare_20260418_parallel23_test/shore1km/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore1km/generate.log)
    - 机器资源现场核对：
      - `512` cores
      - `503 GiB` RAM
      - 并发三套方案资源充足
  - 2026-04-18 12:45 +0800 起新增两条 mesh 诊断分支：
    - MATLAB 风格港口多边形加密：
      - 目录：
        - [`data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418)
      - 模式：
        - `polygon_matlab`
        - `port 1 km + shoreline 2 km`
        - `max_iter = 50`
      - 关键产物：
        - [`port_polygons_wgs84.geojson`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/port_polygons_wgs84.geojson)
        - [`generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/generate.log)
      - 当前进度：
        - `Commencing mesh generation with 442,353 vertices`
        - `Iteration #1` 耗时 `189.355 s`
    - 点加密粗尺度调试：
      - 目录：
        - [`data/test_mesh/point_refine_port3km_shore6km_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/point_refine_port3km_shore6km_20260418)
      - 模式：
        - `point`
        - `port 3 km + shoreline 6 km`
        - `max_iter = 50`
      - 关键产物：
        - [`port_points_wgs84.geojson`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/point_refine_port3km_shore6km_20260418/port_points_wgs84.geojson)
        - [`generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/point_refine_port3km_shore6km_20260418/generate.log)
      - 当前进度：
        - `Commencing mesh generation with 378,353 vertices`
        - `Iteration #1` 耗时 `115.286 s`
        - `Iteration #2` 耗时 `116.193 s`
  - 当前关键路径：
    - 方案目录：
      - [`data/test_mesh/port_refine_compare_20260418/port1km_shore2km/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418/port1km_shore2km)
    - 生成日志：
      - [`data/test_mesh/port_refine_compare_20260418/port1km_shore2km/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418/port1km_shore2km/generate.log)
  - `data/test_mesh` 清理已执行：
    - 保留正在运行的：
      - `data/test_mesh/port_refine_compare_20260418/`
      - `data/test_mesh/port_refine_compare_20260418_parallel23_test/`
    - 删除明确废弃的：
      - `data/test_mesh/tmp_shore2km_20260418/`
      - `data/test_mesh/port_refine_compare_20260418_parallel23/`
- 当前已知风险 / 说明：
  - 当前 Python `point` 港口 refine 不是“港口 buffer 多边形覆盖”，而是“港口点径向 refine”；已新增 `polygon_matlab` 模式对齐旧 MATLAB 的港口尺度覆盖逻辑。
  - `polygon_matlab` 当前只复现了港口多边形尺度函数覆盖本身；旧 MATLAB 脚本中的 `fliter/save/clip` 辅助 shapefile 未在当前仓库找到，因此尚未完整复现其岛屿过滤与 `PORT_PROTECT_KM` 的全部上下文。
  - 原始 `port1km_shore2km` 老任务在 `2026-04-18 04:05:39 +0800` 之后日志没有新的阶段输出；
    - 进程仍存活
    - 但缺少内部迭代日志
    - 因此新增的 `shore1km` / `shore2km` 并行任务已启用更细的 `oceanmesh` 日志，便于后续判断是否真卡死
  - `4.5-44` 范围下，shoreline 裁剪阶段会出现两条 `Shapely.geometry.Polygon Self-intersection ... Applying tiny buffer to make valid.` 警告；
    - 当前尚未证明这会导致失败
    - 但明早若第一方案卡死或失败，优先从这里继续排
  - 之前高复杂度版本在 `feature sizing` 阶段耗时过长，已切换到更可控的夜间配置：
    - 关闭 `feature sizing`
    - 保留 `shoreline distance sizing`
    - 可选加 `port point sizing`
  - 这意味着本轮 compare 是“更直接的尺寸场敏感性试验”，不等于完全复刻先前所有 Python 参数。
- 建议下一步：
  1. 优先同时查看三套方案日志：
     - [`data/test_mesh/port_refine_compare_20260418/port1km_shore2km/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418/port1km_shore2km/generate.log)
     - [`data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore2km/generate.log)
     - [`data/test_mesh/port_refine_compare_20260418_parallel23_test/shore1km/generate.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_compare_20260418_parallel23_test/shore1km/generate.log)
     判断是否已经产出 `mesh_clean.npz` / `fort.14.zero_bathy` / `summary.json`。
  2. 任一方案一旦过网格生成，继续查看其独立 driver 是否已自动推进到：
     - bathy 插值
     - `mesh_check`
     - `westpac_v27_*_tide2d_*`
     - `westpac_v27_*_saola_hkpeak_2p5d_*`
  3. 优先比较新增两条 mesh 诊断分支：
     - `polygon_matlab 1km/2km`
     - `point 3km/6km`
     若二者都能稳定产出 `fort.14.zero_bathy`，再决定是否把其中更合理的一条推进到 bathy/QC/ADCIRC。
  4. 若三套并发任务仍长期卡在 `generate_mesh`，优先继续从 [`scripts/generate_westpac_port_mesh.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/generate_westpac_port_mesh.py) 下调：
     - `distance_coarsen`
     - `max_iter`
     - 或进一步收窄 shoreline 复杂度
     然后按单方案 driver 方式重跑。

## 2026-04-18 v27 saola_hkpeak_2p5d 运行完成确认

- 本次目标：
  - 跟踪 [`westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418) 的 `padcirc` 进度，并确认是否正常结束。
- 实际修改文件：
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
- 已完成验证：
  - `tail -n 80 westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/padcirc.log`
  - `ps -eo pid,etime,cmd | rg 'padcirc|adcirc'`
  - `rg -n 'WarnElev|ErrorElev|WARNING|ERROR|NaN|floating' westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/padcirc.log westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/full_stderr.log`
  - 结果复核：
    - `padcirc.log` 已推进到 `TIME STEP = 216000`
    - `100.00% COMPLETE`
    - `MPI terminated with Status = 0`
    - 现场监控末段进度从 `97.36%` 连续推进到 `100.00%`，无卡死迹象
    - `padcirc.log` 中未检出 `WarnElev`、`ErrorElev`、`NaN` 或 `floating` 相关异常
    - `full_stderr.log` 仅有两条预处理告警：
      - `adcprep step 1 exited with code 1, but completion marker was found in adcprep_step1.log`
      - `adcprep step 2 exited with code 1, but completion marker was found in adcprep_step2.log`
    - 当前目录已生成：
      - [`fort.16`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/fort.16)
      - [`fort.80`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/fort.80)
- 未解决问题 / 风险：
  - `adcprep` 的两条 `WARNING` 没有影响本次积分完成，但如果后续批量复用该脚本，仍建议回看 `run_adcirc.sh` 对返回码和完成标记的判定逻辑。
  - 当前未见 `fort.63` 或 `maxele.63`；若本案例本应输出面场或极值场，需要按 [`fort.15`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/fort.15) 的输出控制项进一步核对。
- 建议下一步：
  1. 若接下来要做 `Saola/HK peak` 结果检查，先基于 [`fort.16`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/fort.16) 和 [`fort.80`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_saola_hkpeak_2p5d_20260418/fort.80) 做第一轮结论。
  2. 若预期应有 `fort.63` / `maxele.63`，优先核对 `fort.15` 的输出开关，再决定是否补跑。

## 2026-04-18 v27_baseline_auto2 长窗提交

- 本次目标：
  - 基于已跑通的 [`westpac_v27_baseline_auto2_tide2d_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide2d_20260418) 建立 `30 d tide-only` 长窗案例，并按用户要求以 `256` 核提交。
- 新增案例目录：
  - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418)
  - 中间曾建立并试提交：
    - [`westpac_v27_baseline_auto2_tide30d_512c_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_512c_20260418)
- 实际修改文件：
  - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.13`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.13)
  - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.14)
  - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.15`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.15)
    - `RNDY = 30`
    - `NBFR = 8`
    - 复用 [`data/hamtide/processed/westpac_v27_baseline_auto2_hamtide.csv`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/hamtide/processed/westpac_v27_baseline_auto2_hamtide.csv)
  - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.15.template`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418/fort.15.template)
  - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/run_adcirc.sh`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418/run_adcirc.sh)
  - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/submit_node91_256.slurm`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418/submit_node91_256.slurm)
  - [`westpac_v27_baseline_auto2_tide30d_512c_20260418/submit_node91_512.slurm`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_512c_20260418/submit_node91_512.slurm)
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
- 已完成验证：
  - `bash -n westpac_v27_baseline_auto2_tide30d_256c_20260418/run_adcirc.sh`
  - `bash -n westpac_v27_baseline_auto2_tide30d_256c_20260418/submit_node91_256.slurm`
  - `fort.15` 关键字段复核：
    - `RNDY = 30`
    - `NBFR = 8`
- 调度状态：
  - 先前 `512c` 试提交流程：
    - `JobID = 360`
    - `Directory = westpac_v27_baseline_auto2_tide30d_512c_20260418`
    - `State = CANCELLED`
    - `Elapsed = 00:01:36`
    - 按用户要求改回 `256` 核后手动停止
  - 当前有效作业：
    - `JobID = 361`
    - `Name = adcirc_wp_v27_30d`
    - `Node = node91`
    - `State = RUNNING`
    - `Start = 2026-04-18T01:32:45`
    - 工作目录：
      - [`westpac_v27_baseline_auto2_tide30d_256c_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide30d_256c_20260418)
  - 当前启动进度：
    - `adcprep` 已顺利完成
    - `slurm-361.out` 已进入 `Running padcirc...`
- 风险与说明：
  - `361` 为正式长窗验证作业，当前还未完成，最终稳定性结论以后续 `padcirc.log` 为准。
  - `512c` 目录保留仅为过程记录，不应继续作为当前主案例目录。
- 建议下一步：
  1. 优先持续监控 `JobID=361` 的早期 `padcirc.log`，确认没有初期 `WarnElev/ErrorElev`。
  2. 若 `361` 能顺利过前期积分，再继续跟踪其 `5%`、`10%`、`100%` 三个关键节点。

## 2026-04-18 oceanmesh Python 环境就绪

- 本次目标：
  - 为后续使用 Python 版 [`tools/oceanmesh/`](/beegfs/home/zhangxianghao/work/adcirc_runs/tools/oceanmesh) 生成网格准备独立 `conda` 环境，并确认包本体可正常导入。
- 实际修改文件：
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
- 环境与安装结果：
  - 已创建 `conda` 环境：
    - `oceanmesh_py311`
    - 路径：
      - `/beegfs/home/zhangxianghao/apprepo/miniconda3/23.9.0/app/envs/oceanmesh_py311`
  - 已安装并验证关键依赖：
    - `numpy`
    - `scipy`
    - `shapely`
    - `geopandas`
    - `fiona`
    - `rasterio`
    - `rioxarray`
    - `scikit-fmm`
    - `scikit-image`
    - `meshio`
    - `pyproj`
    - `netCDF4`
    - `cgal`
  - 已对 [`tools/oceanmesh/`](/beegfs/home/zhangxianghao/work/adcirc_runs/tools/oceanmesh) 执行：
    - `conda run -n oceanmesh_py311 python -m pip install -e tools/oceanmesh`
  - 安装后验证通过：
    - `python = 3.11.15`
    - `import oceanmesh` 成功
    - `import oceanmesh.edgefx` 成功
    - `import oceanmesh.signed_distance_function` 成功
    - `oceanmesh.__file__ = /beegfs/home/zhangxianghao/work/adcirc_runs/tools/oceanmesh/oceanmesh/__init__.py`
    - `oceanmesh.__version__ = 0+untagged.43.ge7053b7.dirty`
- 风险与说明：
  - 当前确认的是“环境 + 包安装 + 基础导入”层面已就绪，还没有开始用这套 Python 链真正生成西太平洋网格。
  - 后续若切换到 `oceanmesh` 生成网格，应优先复用该环境，不要回退到基础 `base` 环境。
- 建议下一步：
  1. 在 `oceanmesh_py311` 环境中写一个最小西太平洋区域脚本，先验证 `Region / Shoreline / generate_mesh` 流程。
  2. 明确 Python 版使用的外边界数据源，是沿用当前修复网格外轮廓，还是另行准备更正式的边界文件。

## 2026-04-18 v27_baseline_auto2 快速试跑

- 本次目标：
  - 对 [`data/test_mesh/v27_baseline_auto2/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2) 做最小 `ADCIRC` 可运行性测试，先验证 `fort.14` 结构、开边界组织和短时积分稳定性。
- 新增案例目录：
  - [`westpac_v27_baseline_auto2_smoke_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_smoke_20260418)
- 实际修改文件：
  - [`westpac_v27_baseline_auto2_smoke_20260418/fort.13`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_smoke_20260418/fort.13)
    - 复制自 [`data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.13`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.13)
  - [`westpac_v27_baseline_auto2_smoke_20260418/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_smoke_20260418/fort.14)
    - 复制自 [`data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.14)
  - [`westpac_v27_baseline_auto2_smoke_20260418/fort.15`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_smoke_20260418/fort.15)
    - 复制自 [`data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.15`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/adcirc_inputs/fort.15)
  - [`westpac_v27_baseline_auto2_smoke_20260418/run_adcirc.sh`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_smoke_20260418/run_adcirc.sh)
    - 复制自外部东太平洋可用模板，便于统一执行 `adcprep + padcirc`
  - [`handoff.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/handoff.md)
- 已完成验证：
  - `bash -n westpac_v27_baseline_auto2_smoke_20260418/run_adcirc.sh`
  - `fort.14` 结构统计：
    - `154089` elements
    - `83639` nodes
    - `3` 条开边界
    - 开边界节点数分别为 `19 / 139 / 26`
  - 深度检查：
    - 全域最小水深 `1.0 m`
    - 全域无非正水深节点
    - 开边界最小水深分别为 `156.51 m / 79.38 m / 56.62 m`
  - 本地 `8` 核短时 smoke test：
    - `timeout 120s ./run_adcirc.sh 8 /beegfs/home/zhangxianghao/apprepo/adcirc/app/bin`
    - `adcprep step1 + step2` 通过
    - 超时前已推进到 `TIME STEP = 22800`
    - 约 `26.39%` 完成当前 `2 d` 积分窗
    - 未出现 `WarnElev` 或 `ErrorElev`
    - `ELMAX = 0`、`SPEEDMAX = 0`，与当前 `NBFR=0` 的零边界强迫设置一致
  - 已基于 HAMTIDE 为 `184` 个开边界节点生成潮汐强迫：
    - 中间文件：
      - [`data/hamtide/processed/westpac_v27_baseline_auto2_hamtide.csv`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/hamtide/processed/westpac_v27_baseline_auto2_hamtide.csv)
    - 分潮集合：
      - `M2 S2 N2 K2 K1 O1 P1 Q1`
    - 共 `1472` 行，等于 `184 x 8`
  - 新建带潮汐开边界的试跑目录：
    - [`westpac_v27_baseline_auto2_tide2d_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide2d_20260418)
  - 本地 `8` 核完整 `2 d tide-only`：
    - `./run_adcirc.sh 8 /beegfs/home/zhangxianghao/apprepo/adcirc/app/bin`
    - `adcprep step1 + step2` 通过
    - `padcirc.log` 推进到 `TIME STEP = 86400`
    - `100.00% COMPLETE`
    - `MPI terminated with Status = 0`
    - 全程未出现 `WarnElev` 或 `ErrorElev`
    - 运行后半段典型量级：
      - `|ELMAX|` 约 `2-3 m`
      - `SPEEDMAX` 峰值约 `3 m/s`
    - 已生成：
      - [`fort.16`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide2d_20260418/fort.16)
      - [`fort.80`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide2d_20260418/fort.80)
- 风险与说明：
  - 这张网格现在已经通过了“带正式潮汐开边界的 `2 d tide-only`”稳定性验证，不再只是零强迫结构测试。
  - 但这仍然只是短窗基线，不等于已经完成长窗 `10-30 d` 稳定性验证。
  - [`run_record.txt`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v27_baseline_auto2/run_record.txt) 记录的边界来源仍是 `wp_clip (not boundary.shp)`，后续如果要作为正式西太平洋基线，还需要确认这就是最终几何方案。
- 建议下一步：
  1. 以 [`westpac_v27_baseline_auto2_tide2d_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_baseline_auto2_tide2d_20260418) 为基线，复制出 `10 d` 或 `30 d` 的长窗 `tide-only` 目录。
  2. 优先继续验证长窗稳定性，而不是马上切到风暴强迫。
  3. 若长窗也稳定，再决定是否把这张网格提升为新的西太平洋标准基线候选。

## 2026-04-18 西太平洋 pw13-only 对照

- 本次目标：
  - 在尽量保留原始西太平洋 `ob5m` 控制量的前提下，只把 nodal attribute 从 `quadratic_friction_coefficient_at_sea_floor` 切到 `primitive_weighting_in_continuity_equation`，测试 `fort.13` 类控制对稳定性的影响。
- 新增案例目录：
  - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418)
- 实际修改文件：
  - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418/fort.14)
    - 复制自原始 `westpac_after_sms_fix_ob5m_tide30d_256c_20260417/fort.14`
  - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/fort.15`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418/fort.15)
    - 仅修改：
      - 运行名
      - `NWP` 对应属性名，从 `quadratic_friction_coefficient_at_sea_floor` 改为 `primitive_weighting_in_continuity_equation`
    - 其余关键控制保持原始 WestPac `ob5m`：
      - `IM=511112`
      - `DTDP=2`
      - `NRAMP=0`
      - `DRAMP=0`
      - `TAU0=-1`
      - `CF=0.0025`
      - `ELSM=-0.05`
  - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/fort.13`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418/fort.13)
    - 新建统一默认值版：
      - `primitive_weighting_in_continuity_equation`
      - 节点数 `245423`
      - 默认值 `0.03`
      - 无非默认节点
  - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/run_adcirc.sh`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418/run_adcirc.sh)
    - 复用支持 `padcirc.log` 的版本
  - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/submit_node92_256.slurm`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418/submit_node92_256.slurm)
    - 固定提交到 `pilot / node92 / 256 tasks`
  - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418/README.md)
- 已完成验证：
  - `bash -n run_adcirc.sh`
  - `bash -n submit_node92_256.slurm`
  - 本地 `adcprep` `step1 + step2`，`256` 核参数下通过：
    - `MNE = 470971`
    - `MNP = 245423`
    - `MNOPE = 3`
    - `MNETA = 413`
    - `MNBOU = 66`
    - `MNVEL = 19648`
    - `MNWP = 1`
    - 新 `fort.13` 已成功本地化
  - 本地 `4` 核短时 smoke test：
    - `timeout 90s ./run_adcirc.sh 4 ...`
    - 在超时前进入积分并跑到至少 `TIME STEP = 1500`
    - 早期出现一串 `WarnElev`，主要在：
      - `51026 = (141.6600357728, 38.9469633886), depth 40.7898 m`
      - `51027 = (141.6627979357, 38.9741477688), depth 28.1968 m`
    - 这批节点不同于上一轮 EastPac-style 版本最终炸解的北部 `3644/3645/4010/3321` 节点簇
- 调度状态：
  - 已提交正式作业：
    - `JobID = 359`
    - `Name = adcirc_wp_pw13only`
    - `Node = node92`
    - `State = FAILED`
    - `Elapsed = 00:01:14`
    - `Start = 2026-04-18T00:16:19`
    - `End = 2026-04-18T00:17:33`
    - 工作目录：
      - [`westpac_after_sms_fix_pw13only_tide30d_256c_20260418/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_pw13only_tide30d_256c_20260418)
  - 失败细节：
    - `padcirc` 实际跑到 `TIME STEP = 31268`
    - 约 `2.41% COMPLETE`
    - 最终触发 `** ERROR: Elevation.gt.ErrorElev, ADCIRC stopping. **`
    - 主要爆点重新集中回北部问题簇：
      - `3645`
      - `4010`
      - `3644`
      - `3322`
      - `3043`
    - 同时伴随次级告警节点：
      - `172230`
      - `173348`
      - `33738`
      - `35841`
- 风险与说明：
  - 这比上一轮 EastPac-style 对照更接近“只试 `fort.13` 影响”，但仍不是数学意义的纯单变量，因为 `fort.15` 中的 nodal attribute 名称必须同步修改才能匹配 `fort.13`。
  - 当前本地 smoke test 已显示更早的 `WarnElev`，说明单纯换成统一 `primitive weighting` 不一定更稳。
- 建议下一步：
  1. 持续监控 `JobID=359` 是否比原始 `ob5m` 更早或更晚炸解。
  2. 重点比较它最终爆点是否仍回到北部 `3644/3645/4010/3321`，还是转移到 `51026/51027` 一带。
  3. 如果 `359` 更差，则说明“统一 `primitive weighting 0.03`”不是当前网格的正确修复方向。

## 2026-04-17 西太平洋 EastPac 控制对照

- 本次目标：
  - 在不改西太平洋修复网格本体的前提下，把运行控制尽量对齐到外部东太平洋基线，再做一次 `30 d / 256 core` 稳定性测试。
- 新增案例目录：
  - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417)
- 实际修改文件：
  - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/fort.14)
    - 复制自 `data/test_mesh/after_sms_fix/fix_angle_repaired_srtm15_ob5m.14`
  - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/fort.15`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/fort.15)
    - 改为 EastPac 风格控制块：
      - `IM=0`
      - `NOLIBF=2`
      - `DTDP=1`
      - `NRAMP=1`
      - `DRAMP=3`
      - `TAU0=-3`
      - `A00/B00/C00=0.35/0.30/0.35`
      - `ELSM=3.0`
    - 保留西太平洋网格相关内容：
      - `SLAM0/SFEA0 = 122.008094 23.576690`
      - 3 条开边界对应的潮汐边界强迫块
  - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/fort.13`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/fort.13)
    - 新建兼容版属性文件：
      - `primitive_weighting_in_continuity_equation`
      - 节点数 `245423`
      - 默认值 `0.03`
      - 无非默认节点
  - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/run_adcirc.sh`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/run_adcirc.sh)
    - 复用外部东太平洋案例的版本，支持 `srun_taskset_localid` 并写 `padcirc.log`
  - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/submit_node92_256.slurm`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/submit_node92_256.slurm)
    - 固定提交到 `pilot / node92 / 256 tasks`
  - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/README.md)
- 已完成验证：
  - `bash -n run_adcirc.sh`
  - `bash -n submit_node92_256.slurm`
  - 本地 `adcprep` `step1 + step2`，`256` 核参数下通过：
    - `MNE = 470971`
    - `MNP = 245423`
    - `MNOPE = 3`
    - `MNETA = 413`
    - `MNBOU = 66`
    - `MNVEL = 19648`
    - `MNWP = 1`
    - `fort.13` 新属性已被成功本地化
  - 本地 `4` 核短时 smoke test：
    - `timeout 90s ./run_adcirc.sh 4 ...`
    - 在超时前已进入积分并跑到 `TIME STEP = 800`
    - `ELMAX` 与 `SPEEDMAX` 仍处于很小量级，未见早期炸解
- 调度状态：
  - 已提交正式作业：
    - `JobID = 358`
    - `Name = adcirc_wp_epctrl30d`
    - `Node = node92`
    - `State = FAILED`
    - `Elapsed = 00:03:17`
    - `Start = 2026-04-17T23:41:59`
    - `End = 2026-04-17T23:45:16`
    - 工作目录：
      - [`westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_eastpacctrl_tide30d_256c_20260417)
  - 失败细节：
    - `padcirc` 实际跑到 `TIME STEP = 129903`
    - 约 `5.01% COMPLETE`
    - 先在 `TIME STEP = 129888` 开始出现 `Elevation.gt.WarnElev`
    - 最终在 `TIME STEP = 129903` 触发 `** ERROR: Elevation.gt.ErrorElev, ADCIRC stopping. **`
    - 主要爆点仍集中在北部同一簇节点：
      - `3645 = (131.6918009252, 43.1225545292), depth 10.7238 m`
      - `4010 = (131.6663900000, 43.1328500000), depth 0.0496 m`
      - `3644 = (131.6900573401, 43.1424152823), depth -12.7079 m`
      - `3321 = (131.7114739043, 43.1472360014), depth 0.1355 m`
  - 对比旧控制量版本：
    - 旧 `westpac_after_sms_fix_ob5m_tide30d_256c_20260417` 在 `TIME STEP = 22654`、约 `1.74%` 时炸解
    - 新 EastPac-style 控制量把炸解明显延后到 `TIME STEP = 129903`、约 `5.01%`
    - 但没有改变“最终仍在同一北部近岸问题区失稳”的结论
- 风险与说明：
  - 这不是对东太平洋案例的逐字节参数拷贝，而是“尽量移植可移植的控制量”。
  - 下列内容必须保留西太平洋自身版本，不能生搬东太平洋：
    - `fort.14`
    - `SLAM0/SFEA0`
    - 开边界潮汐振幅/相位块
  - `fort.13` 中未复制东太平洋那份按节点定制的 `primitive weighting` 空间分布，只采用统一默认值 `0.03`；因此本案例更准确地说是 “EastPac-style controls”。
- 建议下一步：
  1. 与仍在运行的外部东太平洋控制作业 `JobID=357` 对比增长曲线与告警节点。
  2. 把结论收敛到网格/边界局部问题，而不是继续优先怀疑外层控制参数。
  3. 下一轮优先处理北部这簇近岸浅水/露陆节点与边界表达，而不是继续只改 `fort.15`。

## 当前定位

- 本仓库现在只保留未来继续跑 `ADCIRC` 所需的活跃层。
- 历史运行目录、日志、图件和旧交接记录已统一迁入 `archive/`。
- 后续还会复用的工具和数据集已保留在根目录活跃层，没有继续归档。
- 后续如果用户提供新网格，直接按 [docs/new_mesh_runbook.md](/beegfs/home/zhangxianghao/work/adcirc_runs/docs/new_mesh_runbook.md) 执行。

## 根目录当前保留内容

- `docs/`
- `scripts/`
- `tools/`
- `data/`
- `tc/`
- `AGENTS.md`
- `handoff.md`

## 历史内容现在的位置

- 历史完整交接：[`archive/docs/handoff_full_20260417.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/docs/handoff_full_20260417.md)
- 历史运行目录：[`archive/runs/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs)
- 根目录旧 `slurm` 日志：[`archive/logs/root_slurm/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/logs/root_slurm)
- 历史图件：[`archive/results/figures/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/results/figures)
- 历史临时目录：[`archive/tmp/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/tmp)
- 归档结构说明：[`archive/README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/README.md)

## 当前活跃工具和数据

- 活跃数据目录：[`data/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data)
- 活跃工具目录：[`tools/`](/beegfs/home/zhangxianghao/work/adcirc_runs/tools)
- 已恢复的 `OceanMesh2D`：[`tools/OceanMesh2D/`](/beegfs/home/zhangxianghao/work/adcirc_runs/tools/OceanMesh2D)
- 已恢复的观测/中间数据：
  - [`data/uhslc/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/uhslc)
  - [`data/tidal_import/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/tidal_import)
  - [`data/mesh_qc/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/mesh_qc)
  - [`data/SRTM15+.nc`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/SRTM15+.nc)

## 仍值得复用的历史案例

- 西太平洋长时序潮汐基线：[`archive/runs/westpac_long_30d_256c_20260416/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/westpac_long_30d_256c_20260416)
- Doksuri `1.5 d` 成功风暴窗：[`archive/runs/events/2023/doksuri_2023201N13134_exec_1p5d_20260416/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/events/2023/doksuri_2023201N13134_exec_1p5d_20260416)
- Doksuri `2.97 d northdeep` 稳定长窗：[`archive/runs/events/2023/doksuri_2023201N13134_exec_2p97d_northdeep_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/events/2023/doksuri_2023201N13134_exec_2p97d_northdeep_20260417)
- Saola `2.5 d` 峰值风暴窗：[`archive/runs/events/2023/saola_2023234N18128_exec_hkpeak_2p5d_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/events/2023/saola_2023234N18128_exec_hkpeak_2p5d_20260417)

## 当前已验证状态

- 现场复核 `2026-04-18` 调度状态时：
  - `JobID=335` 已被手动取消
  - `sacct` 记录为：
    - `State = CANCELLED by 20002`
    - `End = 2026-04-18T00:18:41`
- 当前 `squeue -j 335,357,359` 已为空；也就是说此刻调度器里没有这些作业的活动条目。

## 下一执行者

1. 等用户提供新网格。
2. 不要在 `archive/` 内继续改历史目录；从历史模板复制出一个新的工作目录。
3. 先做 `fort.14` QC，再做短窗/长窗 `tide-only`，最后才做 `storm`。
4. 每完成一轮新网格测试后，更新本文件，并按需要补充 `docs/run_archive_20260417.md`。

## 2026-04-17 v24 测试网格快速判断

- 检查目录：[`data/test_mesh/v24/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v24)
- 新生成 QC 输出：[`data/test_mesh/v24/mesh_check/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/v24/mesh_check)
- 已确认：
  - `West_Pacific_mesh.14` 结构拓扑是干净的：
    - `Boundary edges not on exterior = 0`
    - `Exterior edges not covered by any boundary chain = 0`
    - 没有极端深度跳变或极端面积比告警
  - `boundary_check_v24.txt` 给出的 3 条开边界位置与 `fort.14` 一致：
    - `top`
    - `right`
    - `bottom`
  - 当前 `fort.14` 所有节点深度均为 `0.0`；用户已确认这是因为此版本还没有插入水深，因此该现象本身当前不作为坏网格证据。
- 当前判断：
  - 这张 v24 在“纯几何/边界拓扑”层面可以视为基本正常。
  - 但在“尺寸控制是否严格兑现”层面仍值得继续复核：
    - 开边界上已观察到最长边约 `77-87 km`
    - 全域最长边约 `111 km`
    - 因而它并不是对 `OB cap` / `max_el` 的严格硬满足版本，而更像是总体趋势上受控、局部仍有放宽。
- 建议下一步：
  - 插入 bathy 后再复核一次：
    - 开边界端点水深
    - 开边界附近 edge length
    - 是否仍有“太平洋转折线被判成岸线”的现象
  - 若后续仍依赖 `OceanMesh2D` 自动边界分类，不要在无 bathy 阶段用深度条件去判断 open boundary。

## 2026-04-17 恢复旧西太平洋基线

- 本次目标：
  - 用户要求恢复旧西太平洋网格，并判断在“不追求很高精度”的前提下是否还能继续跑。
- 实际恢复目录：
  - [`data/restored_cases/westpac_backup_dontaipinyang_20210301_0331_nws0/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/restored_cases/westpac_backup_dontaipinyang_20210301_0331_nws0)
- 恢复文件：
  - `fort.13`
  - `fort.14`
  - `fort.15`
  - `chg_fort15starttime.sh`
  - `README.md`
- 来源：
  - `/beegfs/nas-backup-zxh/node85-data/adcirc-56.0.3/work/BeiDaXiangMu/DonTaiPinYang_SuoXiao/nws0/20210301_0331_TianWenChao`
- 已完成验证：
  - 对恢复版 `fort.14` 运行 [`scripts/check_fort14_mesh.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/check_fort14_mesh.py)
  - QC 输出目录：
    - [`data/restored_cases/westpac_backup_dontaipinyang_20210301_0331_nws0/mesh_check/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/restored_cases/westpac_backup_dontaipinyang_20210301_0331_nws0/mesh_check)
  - 当前结果：
    - `Elements = 483452`
    - `Nodes = 247602`
    - `Open boundaries = 1`
    - `Boundary edges not on exterior = 0`
    - `Exterior edges not covered by any boundary chain = 0`
- 当前判断：
  - 旧西太平洋基线并不是“超高精度特制网格”，但它是一条结构和运行逻辑都更稳定的老链路。
  - 如果用户接受较低精度、以“先跑通且物理上大体合理”为目标，优先回到这条旧基线比继续在当前错误边界几何的新网格上硬调更稳妥。
- 风险与未完成项：
  - 恢复的是 `nws0` 潮汐基线，不是完整新风暴案例。
  - 该旧网格只有 `1` 条开边界，和当前新制网中计划的多段开边界设想不同。
  - QC 中仍有若干深度跳变边，需要结合具体应用场景判断是否可接受。

## 2026-04-17 after_sms_fix 边界复核

- 本次目标：
  - 复核 [`data/test_mesh/after_sms_fix/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix) 是否确实包含 3 条开边界。
- 现有源文件：
  - [`fix_angle.grd`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/fix_angle.grd)
  - [`fix_angle.sms`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/fix_angle.sms)
- 复核结论：
  - `fix_angle.grd` 的边界尾部明确给出：
    - `NOPE = 3`
    - `NETA = 413`
    - `NBOU = 65`
    - `NVEL = 19629`
  - 3 条开边界节点数分别为：
    - `62`
    - `270`
    - `81`
  - 近似坐标范围：
    - `OB#1 lon[134.3876, 140.4320] lat[43.1318, 43.2056]`
    - `OB#2 lon[118.1854, 143.7307] lat[4.7589, 42.7275]`
    - `OB#3 lon[103.4325, 114.6379] lat[4.7589, 4.8104]`
  - 额外发现：
  - 原始 `fix_angle.grd` 不能被当前仓库的 `fort.14` 解析脚本直接读取。
  - 原因是节点编号不连续：
    - 文件头 `NP = 245423`
    - 但节点 ID 最大到 `245438`
    - 存在 `15` 个缺号，且有 `14` 个节点 ID 超过文件头 `NP`
- 本次新增文件：
  - [`fix_angle_renumbered.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/fix_angle_renumbered.14)
    - 将 `fix_angle.grd` 按节点出现顺序重编号为连续 `1..NP`
    - 保留 `3` 条开边界与 `65` 条陆边界
  - 对重编号副本的 QC：
  - 输出目录：
    - [`mesh_check_renumbered/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/mesh_check_renumbered)
  - 结果摘要：
    - `Open boundaries = 3`
    - `Boundary edges not on exterior = 2`
    - `Exterior edges not covered by any boundary chain = 19`
  - 说明：
    - `after_sms_fix` 确实已经不是“只有 1 条开边界”的状态。
    - 但它还不是完全干净的最终 `fort.14`，边界链仍有少量未闭合/未覆盖问题，需要继续修补。

## 2026-04-17 after_sms_fix 边界链修补

- 本次目标：
  - 修复 `fix_angle_renumbered.14` 中剩余的边界链问题：
    - `Boundary edges not on exterior = 2`
    - `Exterior edges not covered by any boundary chain = 19`
- 新增脚本：
  - [`scripts/repair_after_sms_fix_boundaries.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/repair_after_sms_fix_boundaries.py)
- 新增输出：
  - [`data/test_mesh/after_sms_fix/fix_angle_repaired.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/fix_angle_repaired.14)
  - [`data/test_mesh/after_sms_fix/mesh_check_repaired/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/mesh_check_repaired)
- 实际修补内容：
  - 在 `land boundary 5` 中补回两段被跳过的真实外边界节点：
    - `221251 -> 221556 -> 221859 -> 222169 -> 222168 -> 222172`
    - `23919 -> 23681 -> 23682`
  - 追加 1 条原先完全漏掉的闭合陆边界链（`ibtype=1`）：
    - `57867 -> 58782 -> 59696 -> 60637 -> 61611 -> 62668 -> 63744 -> 62670 -> 61615 -> 60639 -> 59698 -> 58784 -> 57867`
- 修补后 QC 结果：
  - `Open boundaries = 3`
  - `Land boundaries = 66`
  - `Boundary edges not on exterior = 0`
  - `Exterior edges not covered by any boundary chain = 0`
  - `Shallow nodes on uncovered exterior edges = 0`
  - `Extreme depth-jump edges = 0`
  - `Extreme adjacent area-ratio edges = 0`
- 当前判断：
  - `fix_angle_repaired.14` 已经达到当前仓库静态边界/拓扑检查口径下的干净状态。
  - 它比原始 `fix_angle.grd` 和中间的 `fix_angle_renumbered.14` 更适合作为下一步 `ADCIRC` 试跑输入。
- 仍需注意：
  - 当前所有节点深度仍为 `0.0`，这说明这一步解决的是边界链与格式问题，不是 bathy 问题。
  - 真正用于物理模拟前，仍应补入 bathymetry，再做一次短窗 `tide-only` 试跑。

## 2026-04-17 after_sms_fix bathy 注入与 tide-only 冒烟

- 本次目标：
  - 把 `after_sms_fix` 修补后的 3 开边界网格补成可进入 `ADCIRC` 运行链的版本，而不再停留在零水深几何检查阶段。
- 新增脚本：
  - [`scripts/interpolate_fort14_bathy_from_srtm15.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/interpolate_fort14_bathy_from_srtm15.py)
    - 从 [`data/SRTM15+.nc`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/SRTM15+.nc) 按网格包围盒切出 DEM 子区
    - 对 `fort.14` 节点做规则网格双线性插值
    - 输出新的带 bathy `fort.14`
    - 可选仅对开边界节点施加最小水深钳制
- 新增中间与最终网格：
  - 原始插值版：
    - [`data/test_mesh/after_sms_fix/fix_angle_repaired_srtm15_raw.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/fix_angle_repaired_srtm15_raw.14)
    - [`data/test_mesh/after_sms_fix/mesh_check_srtm15_raw/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/mesh_check_srtm15_raw)
  - 开边界最小水深 `5 m` 修复版：
    - [`data/test_mesh/after_sms_fix/fix_angle_repaired_srtm15_ob5m.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/fix_angle_repaired_srtm15_ob5m.14)
    - [`data/test_mesh/after_sms_fix/mesh_check_srtm15_ob5m/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/after_sms_fix/mesh_check_srtm15_ob5m)
- 关键结果：
  - 原始 SRTM15+ 插值后：
    - 全域深度范围：`-1637.897` 到 `10248.641 m`
    - `413` 个开边界节点中有 `18` 个落到 `<= 0 m`
    - 3 条开边界分别有 `8 / 6 / 4` 个非正水深节点
  - `ob5m` 修复后：
    - 对 `20` 个开边界浅水/露陆节点施加 `min depth = 5 m`
    - 开边界深度范围变为：`5.000` 到 `8188.572 m`
    - `fort.14` 拓扑仍保持干净：
      - `Boundary edges not on exterior = 0`
      - `Exterior edges not covered by any boundary chain = 0`
- 新增可运行短窗目录：
  - [`westpac_after_sms_fix_ob5m_tide2d_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide2d_20260417)
  - 目录内已冻结：
    - `fort.14`：来自 `fix_angle_repaired_srtm15_ob5m.14`
    - `fort.13`：最小合法 uniform `quadratic_friction_coefficient_at_sea_floor = 0.0025`
    - `fort.15.template`：来自 `archive/runs/westpac_test_open_boundary/fort.15`
    - `hamtide_boundary.csv`：由 [`scripts/extract_hamtide_boundary.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/extract_hamtide_boundary.py) 生成
    - `fort.15`：由 [`scripts/build_tidal_fort15.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/build_tidal_fort15.py) 生成，`RNDAY = 2.0`
    - `run_adcirc.sh`
    - `README.md`
- 已完成验证：
  - `python3 -m py_compile scripts/interpolate_fort14_bathy_from_srtm15.py`
  - `python3 scripts/check_fort14_mesh.py --fort14 data/test_mesh/after_sms_fix/fix_angle_repaired_srtm15_raw.14 ...`
  - `python3 scripts/check_fort14_mesh.py --fort14 data/test_mesh/after_sms_fix/fix_angle_repaired_srtm15_ob5m.14 ...`
  - `python3 scripts/extract_hamtide_boundary.py --fort14 westpac_after_sms_fix_ob5m_tide2d_20260417/fort.14 ...`
  - `python3 scripts/build_tidal_fort15.py --template-fort15 westpac_after_sms_fix_ob5m_tide2d_20260417/fort.15.template ... --runday 2.0`
  - `bash -n westpac_after_sms_fix_ob5m_tide2d_20260417/run_adcirc.sh`
  - 使用 `/beegfs/home/zhangxianghao/apprepo/adcirc/app/bin/adcprep` 对该目录执行 `step1 + step2`
    - `ADCPREP COMPLETED`
    - 识别结果：
      - `MNOPE = 3`
      - `MNETA = 413`
      - `MNBOU = 66`
      - `MNVEL = 19648`
      - `MNWP = 1`
  - 使用 `mpirun -np 4 padcirc` 做 `90 s` 冒烟：
    - 超时返回码 `124`，属于人为 `timeout`
    - 模型已真正进入积分并推进到：
      - `TIME STEP = 1500` (`1.74%`)
      - `TIME STEP = 1800` (`2.08%`)
    - 没有在读入/预处理阶段崩溃
- 当前判断：
  - 这张 SMS 修补后的西太平洋网格，现在已经被补成“能进入 ADCIRC 积分”的 `tide-only` case。
  - 若用户目标是“先跑通，不追求高精度”，当前最可用入口就是：
    - [`westpac_after_sms_fix_ob5m_tide2d_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide2d_20260417)
- 风险与未完成项：
  - `ob5m` 方案对 `20` 个开边界节点做了工程性最小水深修补，目的是先保证边界可运行，不代表这些位置的岸线/浅滩物理上已最优。
  - `mesh_check_srtm15_raw` 与 `mesh_check_srtm15_ob5m` 仍报告 `5584` 条 extreme depth-jump edges，这更多反映原始 topo-bathy 与岸线过渡陡，不等价于立即不可跑，但长窗仍值得继续盯。
  - `padcirc_smoke.log` 中有持续的 `Elevation.gt.WarnElev`，主要落在 `node 51027` 附近：
    - 该点坐标约 `(141.6628E, 38.9741N)`，深度 `28.20 m`
    - 属于 `land boundary 6`
    - 当前 `90 s` 冒烟内并未导致立即炸解，但长窗稳定性仍需继续验证
- 建议下一步：
  1. 直接在 [`westpac_after_sms_fix_ob5m_tide2d_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide2d_20260417) 上跑完整 `2 d tide-only`。
  2. 若完整 `2 d` 稳定，再复制该目录做 `10 d tide-only` 基线。
  3. 若后续仍在 `node 51027 / 51026` 一带出现持续放大，再优先对该局部做最小 bathy 平滑，且不要改动开边界节点。

## 2026-04-17 after_sms_fix 30d 256c 长窗提交

- 本次目标：
  - 按用户要求，基于当前 `after_sms_fix_ob5m` 可运行网格，直接开一个 `256` 核、`30 d` 的 `tide-only` 长窗试跑。
- 新增目录：
  - [`westpac_after_sms_fix_ob5m_tide30d_256c_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide30d_256c_20260417)
- 目录内冻结文件：
  - `fort.14`
    - 复制自 [`westpac_after_sms_fix_ob5m_tide2d_20260417/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide2d_20260417/fort.14)
  - `fort.13`
    - 复制自 [`westpac_after_sms_fix_ob5m_tide2d_20260417/fort.13`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide2d_20260417/fort.13)
  - `fort.15.template`
    - 复制自 [`westpac_after_sms_fix_ob5m_tide2d_20260417/fort.15.template`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide2d_20260417/fort.15.template)
  - `hamtide_boundary.csv`
    - 复制自 [`westpac_after_sms_fix_ob5m_tide2d_20260417/hamtide_boundary.csv`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide2d_20260417/hamtide_boundary.csv)
  - `fort.15`
    - 由 [`scripts/build_tidal_fort15.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/build_tidal_fort15.py) 重生，主要变更为 `RNDAY = 30.0`
  - `run_adcirc.sh`
  - [`README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide30d_256c_20260417/README.md)
  - [`submit_node91_256.slurm`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide30d_256c_20260417/submit_node91_256.slurm)
- 已完成验证：
  - `bash -n run_adcirc.sh`
  - `bash -n submit_node91_256.slurm`
  - 检查 `fort.15`：
    - `RNDAY = 30`
    - `NBFR = 8`
  - 在新目录本地先执行 `256` 核 `adcprep step1 + step2`
    - `ADCPREP COMPLETED`
    - 识别参数：
      - `MNPROC = 256`
      - `MNOPE = 3`
      - `MNETA = 413`
      - `MNBOU = 66`
      - `MNVEL = 19648`
      - `MNWP = 1`
- 集群提交状态：
  - 已提交：
    - `sbatch submit_node91_256.slurm`
  - 当前作业：
    - `JobID = 356`
    - `Partition = pilot`
    - `NodeList = node91`
    - `NumTasks = 256`
    - `TimeLimit = 48:00:00`
  - 启动确认：
    - [`slurm-356.out`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide30d_256c_20260417/slurm-356.out) 已显示：
      - `Preparing subdomain files with adcprep...`
      - `ADCPREP COMPLETED`
      - `INFO: ADCIRC_Run: Begin timestepping.`
    - 当前已推进到：
      - `TIME STEP = 4800`
      - `0.37% COMPLETE`
- 当前判断：
  - 这条 `30 d / 256c` 试跑链路已经真正启动，不是只停在排队或预处理阶段。
  - 当前最值得继续盯的是：
    - [`slurm-356.out`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide30d_256c_20260417/slurm-356.out)
    - [`slurm-356.err`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_after_sms_fix_ob5m_tide30d_256c_20260417/slurm-356.err)
    - 后续生成的 `padcirc.log` / `fort.16`
- 风险与未完成项：
  - 这只是刚起跑阶段，尚未证明 `30 d` 长窗一定稳定。
  - 先前短窗中出现过 `node 51027 / 51026` 一带的 `WarnElev`，长窗仍应优先盯这一片区。
  - 当前 `slurm-356.err` 里出现了 `adcprep` 返回码非零但日志含 completion marker 的 warning，这一行为与现有 `run_adcirc.sh` 兼容，不等价于预处理失败。
- 建议下一步：
  1. 继续观察 `JobID=356` 的 `slurm-356.out` 是否出现持续放大、`WarnElev`、`ErrorElev` 或 MPI 退出。
  2. 若 `30 d` 中途失败，先不要重制网格，先定位是哪个节点/区域开始放大。
  3. 若 `30 d` 真正跑完，再把这套目录作为当前 `after_sms_fix` 网格的首个长窗 `tide-only` 基线。

## 2026-04-17 外部 DonTaiPinYang 30d 256c 对照试跑

- 本次目标：
  - 按与 `after_sms_fix` 长窗相同的格式，给“外部东太平洋 DonTaiPinYang”做一个 `256c / 30d / tide-only` 对照试跑，判断当前炸解是否更像网格本身问题，而不是环境/求解器普遍问题。
- 关键核实：
  - 已确认：
    - [`data/restored_cases/westpac_backup_dontaipinyang_20210301_0331_nws0/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/restored_cases/westpac_backup_dontaipinyang_20210301_0331_nws0/fort.14)
    - [`archive/runs/events/2009/external_dontaipinyang_2009101200_nws5_speedtest/np256/fort.14`](/beegfs/home/zhangxianghao/work/adcirc_runs/archive/runs/events/2009/external_dontaipinyang_2009101200_nws5_speedtest/np256/fort.14)
  - 上述两份 `fort.14` `cmp` 结果为一致，说明恢复的 `nws0` 基线和外部东太平洋 `DonTaiPinYang` 用的是同一张网格。
- 新增目录：
  - [`external_dontaipinyang_tide30d_256c_20260417/`](/beegfs/home/zhangxianghao/work/adcirc_runs/external_dontaipinyang_tide30d_256c_20260417)
- 目录内文件：
  - `fort.14`
    - 复制自恢复的外部 `nws0` 基线
  - `fort.13`
    - 复制自恢复的外部 `nws0` 基线
  - `fort.15`
    - 基于恢复的外部 `nws0` 基线修改：
      - run description 改为 `DonTaiPinYangTide30d`
      - run id 改为 `external_dtp_30d_256c`
      - `RNDAY = 30`
  - `run_adcirc.sh`
  - [`README.md`](/beegfs/home/zhangxianghao/work/adcirc_runs/external_dontaipinyang_tide30d_256c_20260417/README.md)
  - [`submit_node91_256.slurm`](/beegfs/home/zhangxianghao/work/adcirc_runs/external_dontaipinyang_tide30d_256c_20260417/submit_node91_256.slurm)
- 已完成验证：
  - `bash -n run_adcirc.sh`
  - `bash -n submit_node91_256.slurm`
  - 本地 `256` 核 `adcprep step1 + step2`
    - `ADCPREP COMPLETED`
    - 识别参数：
      - `MNPROC = 256`
      - `MNE = 483452`
      - `MNP = 247602`
      - `MNOPE = 1`
      - `MNETA = 160`
      - `MNBOU = 34`
      - `MNVEL = 11692`
      - `MNWP = 1`
    - 运行时提示：
      - `NTIF and NTIP are not consistent`
      - `Program will reset NTIP = 0 and continue`
      - 该提示未阻止预处理完成
- 集群提交状态：
  - 已提交：
    - `sbatch submit_node91_256.slurm`
  - 最终作业状态：
    - `JobID = 357`
    - `Partition = pilot`
    - `NodeList = node91`
    - `NumTasks = 256`
    - `State = COMPLETED`
    - `ExitCode = 0:0`
    - `Start = 2026-04-17T23:24:01`
    - `End = 2026-04-18T00:13:21`
    - `Elapsed = 00:49:20`
  - 已确认：
    - [`slurm-357.out`](/beegfs/home/zhangxianghao/work/adcirc_runs/external_dontaipinyang_tide30d_256c_20260417/slurm-357.out) 显示：
      - `ADCPREP COMPLETED`
      - `Running padcirc...`
    - [`padcirc.log`](/beegfs/home/zhangxianghao/work/adcirc_runs/external_dontaipinyang_tide30d_256c_20260417/padcirc.log) 最终推进到：
      - `TIME STEP = 2592000`
      - `100.00% COMPLETE`
      - 末尾 `MPI terminated with Status = 0`
- 当前判断：
  - 外部东太平洋同网格基线在同样 `256c / 30d / tide-only` 格式下已经完整顺利跑完。
  - 从完成日志看，没有出现导致作业失败的 `WarnElev/ErrorElev` 连锁失稳。
  - 这使得“当前 `after_sms_fix` 长窗炸解更偏向网格/边界局部问题，而不是求解环境普遍问题”的判断更强。
- 风险与未完成项：
  - 该对照已经完成，因此这部分不再是未完成项。
- 建议下一步：
  1. 继续把 `357` 作为“环境和外部基线可完整跑通”的参照。
  2. 优先回到 `after_sms_fix` 的局部网格/边界修复，不必再把问题归因到软件栈整体。

## 2026-04-18 port_refine_polygon_matlab_1km_2km 炸解时间核实

- 本次目标：
  - 将 `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/` 中已生成的 `mesh_clean.npz` 恢复为可跑 ADCIRC 的 `fort.14` 网格，并做一次 `2 d / tide-only / 16 核` 试跑，核实该港口加密网格的实际炸解时间。
- 实际修改 / 新增文件：
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/rebuild_from_archive.log`
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/fort.14.zero_bathy`
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/fort.14`
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/interpolate_bathy.log`
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/mesh.png`
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/summary.json`
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/mesh_qc.log`
  - `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/mesh_check/`
  - `westpac_v27_port_refine_polygon_matlab_1km_2km_tide2d_20260418_blowupcheck/`
- 为什么这样做：
  - 该 case 原目录之前只有 `mesh_clean.npz` 和生成日志，无法直接判断 ADCIRC 稳定性。
  - 需要先从现有清理后网格恢复边界、插值水深、生成潮汐边界和 `fort.15`，再用与基线 `tide2d` 一致的运行骨架做最小化对照试跑。
- 已完成验证：
  - 使用当前 `scripts/generate_westpac_port_mesh.py --mesh-archive ...` 从现有 `mesh_clean.npz` 成功重建边界。
    - 非流形边界节点已被拆分修复。
    - 成功写出 `fort.14.zero_bathy` 和 `summary.json`。
  - `python scripts/interpolate_fort14_bathy_from_srtm15.py ...`
    - 成功写出带水深的 `fort.14`
    - 节点数 `367155`
    - 开边界浅水钳制 `< 50 m` 的节点数 `37`
  - `python scripts/check_fort14_mesh.py ...`
    - `Exterior edges not covered by any boundary chain: 0`
    - `Boundary edges not on exterior: 0`
    - 但 `Repeated boundary nodes: 258`
    - 且 `WARNING: read14FindDims: Number of land boundary nodes was set to 1211 but 1209 were found.` 在运行时出现
  - 新建试跑目录 [`westpac_v27_port_refine_polygon_matlab_1km_2km_tide2d_20260418_blowupcheck/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_port_refine_polygon_matlab_1km_2km_tide2d_20260418_blowupcheck)
    - 复制基线 `tide2d` 的 `fort.13`、`fort.16`、`run_adcirc.sh`
    - 替换为新网格的 `fort.14`
    - 提取 HAMTIDE 边界并生成新的 `fort.15`
    - `bash -n run_adcirc.sh` 通过
    - `./run_adcirc.sh 16 /beegfs/home/zhangxianghao/apprepo/adcirc/app/bin` 已完成试跑
  - 试跑结果：
    - 首次 `WarnElev`：
      - `TIME STEP = 958`
      - `TIME = 1916 s`
      - 约 `0h31m56s`
      - 初始异常点主要出现在 `node 136742`
    - 最终炸解：
      - `TIME STEP = 33802`
      - `TIME = 67604 s`
      - 约 `18h46m44s`
      - `ELMAX = -1.0208E+003 AT NODE 38532`
      - `** ERROR: Elevation.gt.ErrorElev, ADCIRC stopping. **`
      - `MPI terminated with Status = 0`
    - 对比：
      - `westpac_v27_shore2km_tide2d_20260418_parallel23_test` 的炸解时刻是 `59802 s`，约 `16h36m42s`
      - 当前港口加密 case 实际比 `shore2km` 多坚持了 `7802 s`，约 `2h10m02s`
- 当前判断：
  - “是否加密”不是唯一决定炸解快慢的因素。
  - 该港口加密网格虽然很早出现 `WarnElev`，但并未立刻发散，而是在更晚的时刻换到另一个节点 `38532` 后触发 `ErrorElev`。
  - 与 `shore2km` 相比，这个 case 的异常模式更像“长期带局部告警运行，最后在另一处失稳”，而不是“早告警即早炸”。
- 未解决问题 / 风险：
  - `Repeated boundary nodes: 258`
  - 运行期 `read14FindDims` 的 land-boundary 节点数不一致 warning 仍未解释清楚
  - 目前还没有把 `node 136742` 和最终炸点 `node 38532` 映射回具体地理位置做局部网格诊断
- 建议下一步：
  1. 先把 `node 136742` 与 `node 38532` 映射到经纬度和邻近单元，确认是不是同一片局部海岸/港口区域。
  2. 对照 `shore2km` 的炸点区域，看两者是否共享同一类边界闭合、浅滩或局部过陡水深问题。
  3. 若继续比较“加密尺度 vs 稳定性”，下一轮应控制变量，只改 `max_iter` 或只改港口加密尺度，不要同时混入不同边界/水深细节。

## 2026-04-18 port_refine_polygon_matlab_1km_2km 违规小岛屿填补规则实验

- 本次目标：
  - 在 `scripts/generate_westpac_port_mesh.py` 中增加“删除违规小岛屿”的正式规则，但实现方式不是单纯在导出 `fort.14` 时删 boundary，而是在网格拓扑里填补贴近开边界、面积很小的闭合小环。
  - 在 `data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/` 上做一次独立实验，并启动一份新的 `tide2d` 稳定性对照。
- 实际修改 / 新增文件：
  - 修改 [`scripts/generate_westpac_port_mesh.py`](/beegfs/home/zhangxianghao/work/adcirc_runs/scripts/generate_westpac_port_mesh.py)
  - 新增目录 [`data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/exp_fill_closed_islands/`](/beegfs/home/zhangxianghao/work/adcirc_runs/data/test_mesh/port_refine_polygon_matlab_1km_2km_20260418/exp_fill_closed_islands)
  - 新增目录 [`westpac_v27_port_refine_polygon_matlab_1km_2km_fill_closed_tide2d_20260418_blowupcheck/`](/beegfs/home/zhangxianghao/work/adcirc_runs/westpac_v27_port_refine_polygon_matlab_1km_2km_fill_closed_tide2d_20260418_blowupcheck)
- 为什么这样做：
  - 之前尝试过“只在 `fort.14` 导出阶段过滤 closed land boundary”，这会导致 `Exterior edges not covered by any boundary chain > 0`，本质上是坏网格。
  - 这次改成先识别满足阈值的小闭环，再用耳切法把闭环内部三角化并补回网格，之后重新提取 boundary cycles、重新分类 open/land boundary。
- 已完成验证：
  - 脚本新增参数：
    - `--closed-island-max-nodes`
    - `--closed-island-max-area-km2`
    - `--closed-island-max-open-distance-km`
  - 脚本主流程已改为：
    - 先从 mesh 提取 boundary cycles
    - 使用 open boundary 距离 + 节点数 + 面积联合筛选小闭环
    - 在网格拓扑中补三角形
    - 重新 `extract_boundary_cycles` / `classify_outer_cycle`
    - 最后再导出 `fort.14`
  - `python -m py_compile scripts/generate_westpac_port_mesh.py` 通过。
  - 在 `port_refine_polygon_matlab_1km_2km_20260418` 上使用以下保守阈值做实验：
    - `nodes <= 24`
    - `area <= 250 km^2`
    - `min distance to open boundary <= 20 km`
  - 实际填补了 `3` 个闭环，共新增 `38` 个三角形：
    - `closed_99`: `19` 节点，`125.047 km^2`，距开边界 `13.441 km`
    - `closed_202`: `24` 节点，`216.122 km^2`，距开边界 `8.987 km`
    - `closed_247`: `4` 节点，`41.236 km^2`，距开边界 `0 km`
  - 实验网格结果：
    - `boundary_cycles`: `252 -> 250`
    - `land_boundaries`: `255 -> 253`
    - `num_cells`: `704189 -> 704226`
  - `fort.14.zero_bathy` QC：
    - `Exterior edges not covered by any boundary chain: 0`
    - `Boundary edges not on exterior: 0`
    - `Repeated boundary nodes: 256`，比原 case 的 `258` 略少
  - 带水深 `fort.14` QC：
    - `Exterior edges not covered by any boundary chain: 0`
    - `Boundary edges not on exterior: 0`
    - `Extreme depth-jump edges: 1399`，原 case 为 `1391`
  - 新 `tide2d` 对照目录已创建并启动：
    - 复用了原 `westpac_v27_port_refine_polygon_matlab_1km_2km_tide2d_20260418_blowupcheck/` 的强迫和运行脚本
    - 仅替换为 `exp_fill_closed_islands/fort.14`
    - `adcprep` 已成功完成
    - `padcirc` 已启动进入时间推进
    - 目前已观测到与原 case 相同的首次预警：
      - `TIME STEP = 958`
      - `TIME = 1916 s`
      - `ELMAX ~ -29.63 m at node 136742`
- 当前判断：
  - 这套“违规小岛屿删除规则”已经从“导出时删 boundary”纠正为“网格级填闭环”，几何拓扑上是成立的。
  - 至少对这一个 case，它确实删除了 3 个贴近开边界的小闭环，而且没有引入未覆盖外边。
  - 但从动力学上看，至少到首个 `WarnElev` 为止，它还没有改变最早失稳信号的位置和时刻。
- 未解决问题 / 风险：
  - `padcirc` 仍有 `read14FindDims` 类 warning，只是计数从原 case 的 `1211 vs 1209` 变成了新 case 的 `1673 vs 1671`。
  - 新 `tide2d` 试跑仍在进行，尚未得到最终炸解时间，不能下“稳定性已改善”结论。
  - `Extreme depth-jump edges` 没有下降，说明真正主控不稳定性的因素很可能仍然在水深跳变或其他局部拓扑/边界细节，而不是这 3 个小闭环本身。
- 建议下一步：
  1. 继续盯住 `westpac_v27_port_refine_polygon_matlab_1km_2km_fill_closed_tide2d_20260418_blowupcheck/`，记录最终炸解时间并与原 `67604 s` 做直接对比。
  2. 若最终炸解时间几乎不变，则把后续精力从“小伪岛屿”转到 `node 136742`、`node 38532` 周边的局部水深梯度和单元质量。
  3. 若要扩大这条规则的适用范围，建议继续保持三重阈值联判，不要只按节点数或面积单独删岛。
