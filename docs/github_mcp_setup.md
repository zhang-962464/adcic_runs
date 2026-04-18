# GitHub MCP Setup

This document records the recommended GitHub MCP setup for the current Codex environment on
`/beegfs/home/zhangxianghao/work/adcirc_runs`.

## Current Local Facts

- Codex config file:
  - `/beegfs/home/zhangxianghao/.codex/config.toml`
- Existing MCP style:
  - local `stdio` servers declared under `[mcp_servers.<name>]`
- Current blockers:
  - no GitHub PAT has been configured yet

## Docker Status On This Machine

Verified on `2026-04-18`:

- `docker` command is installed
- Docker daemon is running
- official image pull succeeded:
  - `ghcr.io/github/github-mcp-server:latest`

One machine-specific detail remains:

- the current shell session has not refreshed supplementary groups yet
- direct `docker ...` currently fails with permission denied on `/var/run/docker.sock`
- `sg docker -c 'docker ...'` works correctly

This means there are two valid ways forward:

1. re-login / refresh group membership, then use plain `docker`
2. before re-login, wrap the MCP server command with `sg docker -c '...'`

## What Can Be Prepared Now

These steps do not depend on Docker and can be done in parallel:

1. Create a private GitHub repository for this project
2. Prepare a GitHub Personal Access Token
3. Decide whether MCP should start in read-only mode
4. Keep the final Codex config snippet ready for paste-in once Docker is available

## Recommended First-Stage Policy

Start conservatively:

- Use a **private** GitHub repository
- Use a **fine-grained PAT** or minimally scoped classic PAT
- Start GitHub MCP in **read-only mode**
- Only enable write-capable workflows after the repo structure is stable

## Recommended PAT Scope

For initial repository browsing and PR/issue reading, start with the minimum set you need.

Practical first pass:

- repository read access for the target private repo(s)
- pull request read access
- issues read access
- metadata read access

If you later want the MCP server to create branches, PRs, issue comments, or modify files, expand
permissions only after confirming the read-only workflow is stable.

## Recommended Launcher Script

To avoid writing the PAT into `config.toml`, the preferred local setup is a small launcher script:

- `/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh`

Behavior:

- checks that `docker` exists
- requires `GITHUB_PERSONAL_ACCESS_TOKEN` from the shell environment
- prefers direct `docker run ...` when the session already has docker access
- falls back to `sg docker -c 'docker run ...'` when the current login session has not refreshed group membership yet

This keeps the token out of the Codex config file and makes the same config work both before and
after the next re-login.

## Codex Config Snippet

When a PAT has been created, append the following block to:

- `/beegfs/home/zhangxianghao/.codex/config.toml`

```toml
[mcp_servers.github]
command = "/beegfs/home/zhangxianghao/.codex/bin/github-mcp.sh"

[mcp_servers.github.env]
GITHUB_READ_ONLY = "1"
GITHUB_TOOLSETS = "default"
```

Shell-side requirement before starting Codex:

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN=YOUR_GITHUB_PAT
```

Notes:

- `GITHUB_READ_ONLY=1` keeps the first-stage setup safe
- `GITHUB_TOOLSETS=default` is the simplest starting point
- the PAT stays in the shell environment rather than being committed to `config.toml`
- after a future re-login, the same launcher script will automatically start using plain `docker`

## Optional Write-Capable Upgrade

Only after read-only access works and you want AI to modify GitHub resources:

- remove `GITHUB_READ_ONLY=1`
- expand PAT permissions carefully

Do not do this first.

## Validation Sequence

After the PAT is ready and the config snippet is added:

1. Verify Docker can access the GitHub container registry

```bash
docker pull ghcr.io/github/github-mcp-server
```

2. Export the PAT in the shell that launches Codex

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN=YOUR_GITHUB_PAT
```

3. Restart Codex

4. Confirm the GitHub MCP server appears alongside the existing `memory-keeper` MCP

5. Test only read-style operations first:
  - list repo context
  - inspect files
  - inspect issues / PRs

## References

- GitHub Docs:
  - https://docs.github.com/en/copilot/how-tos/provide-context/use-mcp/use-the-github-mcp-server
- Official repository:
  - https://github.com/github/github-mcp-server
