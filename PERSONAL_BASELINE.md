# 个人版本维护规则（2026-12-12 起）

> **核心决定：不再执行 `hermes update`。只手动挑选合并有用的上游改动。**

## 为什么

`hermes update` 会拉取上游全部改动，与我们 9 个定制提交冲突，且 `.git` 会无限膨胀
（2026-12-12 清理过 1GB 的 `tmp_pack_*` 垃圾）。我们的定制（飞书家庭身份映射、
pending-media buffer 等）上游永远不会有 —— 上游不知道有「咩咩」这个用户。

## 基线信息

| 项 | 值 |
|---|---|
| 基线 tag | `baseline-20261212` |
| 基线 commit | `9df40f294f` |
| 上游基线 | NousResearch/hermes-agent v0.14.0 |
| 私有远端 | `keith` → `git@github.com:KeithMorning/hermes-agent.git` |
| 上游远端 | `origin` → https://github.com/NousResearch/hermes-agent.git |
| 工作目录 | `/home/kml/.hermes/hermes-agent` |

## 日常改造流程

```bash
cd /home/kml/.hermes/hermes-agent

# 1. 从基线拉分支（永远不要直接在 main 上改）
git checkout main
git checkout -b feat/<功能名>

# 2. 让 agy 改（或自己改）
#    agy --model claude-sonnet-5-5-medium --dangerously-skip-permissions -c -p "<任务>"

# 3. 验证后提交
git add -A && git commit -m "feat: <描述>"

# 4. 满意 → 合并回 main
git checkout main && git merge --no-ff feat/<功能名>

# 5. 不满意 → 丢弃分支（main 永远干净可用）
git checkout main && git branch -D feat/<功能名>
```

## 从上游挑选改动（替代 `hermes update`）

```bash
# 1. 只 fetch，不 merge
git fetch origin

# 2. 看上游有什么新东西（只看标题）
git log --oneline main..origin/main | head -30

# 3. 找到想要的 commit，看它改了什么
git show <sha> --stat

# 4. 单个 commit → cherry-pick
git checkout -b upstream/<描述>
git cherry-pick <sha>
# 验证后合并回 main

# 5. 大版本升级 → 单独分支先试
git checkout -b upgrade/v0.15
git merge origin/main       # 或 origin/<tag>
# 跑测试，验证无误再合回 main
```

**不要 `git pull` 或 `git merge origin/main` 直接进 main。**

## 合并上游时的冲突重点

这 3 个文件我们改过，上游一动就会冲突，必须人工看：

| 文件 | 我们的改动 |
|---|---|
| `gateway/platforms/feishu.py` | +140 行 pending-media buffer + 身份映射 |
| `agent/auxiliary_client.py` | Gemini `GEMINI_HTTPS_PROXY` |
| `tools/vision_tools.py` | `max_tokens` 2000→32000 |

冲突时**保留我们的逻辑，吸收上游的结构改进**。

## 关掉更新提示（可选）

`hermes_cli/banner.py` 的 `check_for_updates()` 每次启动 CLI 会查 `origin/main`
落后几个提交并提示。既然不再跟随上游，这个提示只剩干扰。

关闭方式（任选）：
- 忽略提示（无害，只是显示）
- 想彻底静音：改 `banner.py` 让 `check_for_updates()` 直接 `return None`
  （作为本地提交进基线，但下次合并上游 banner.py 会冲突）

## 绝对不要做的

- ❌ `hermes update` / `hermes update --check` 后跟更新
- ❌ `git pull`（会 merge 上游全部改动）
- ❌ 在 `main` 上直接改代码（永远走分支）
- ❌ 让 agy 直接改 `main`
- ❌ 删 `keith` remote 或 force push 覆盖 `keith/main`

## 定期维护

`.git` 会因上游 fetch 缓慢膨胀。每月检查一次：

```bash
cd /home/kml/.hermes/hermes-agent
du -sh .git
git count-objects -vH | grep -E 'size-pack|count'
# 若有 tmp_pack_* 残留（OOM 中断留下的），直接删：
find .git -name 'tmp_pack_*' -delete
# 深度清理（慎用，会重写历史）：
# git gc --aggressive --prune=now
```

## 备份

`backup_core.sh` 已包含 `~/.hermes/hermes-agent` 的关键配置。
**但 `.git` 1.7G 不在备份范围**（太大）。真正的代码备份靠 `keith` 远端。

确认基线安全：
```bash
git log --oneline -1 keith/main    # 应等于本地 main HEAD
git ls-remote --tags keith | grep baseline
```
