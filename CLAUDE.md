# 双 Agent 协作管道

本项目使用 Claude Code（设计师）+ Trae（工程师）分工协作。

## 快速启动

```bash
# 启动所有监听器
.agent-pipeline/restart.sh start

# 查看状态
.agent-pipeline/restart.sh status

# 查看日志
.agent-pipeline/restart.sh logs

# 启动监控界面
python3 .agent-pipeline/monitor.py
# 浏览器访问 http://localhost:8765/
```

## 目录结构

```
项目根目录/
├── .agent-pipeline/          # 协作机制（与业务代码分离）
│   ├── pipeline.py           # 主管道：检测任务变化，发信号
│   ├── trae-watcher.py       # Trae 端监听器
│   ├── claude-watcher.py     # Claude 端监听器（自动审核）
│   ├── restart.sh            # 一键启停管道
│   ├── monitor.html          # Web 监控界面
│   ├── monitor.py            # 监控 HTTP 服务器
│   └── status.sh             # 命令行状态查看
│
├── .claude/
│   ├── hooks/                # Claude Code 钩子
│   │   ├── design-complete.sh
│   │   ├── review-complete.sh
│   │   └── check-pending-reviews.sh
│   ├── tasks/
│   │   ├── design/           # 设计稿目录（Claude Code 写入）
│   │   ├── code/             # 任务队列（pending/done/notice）
│   │   └── review/           # 审核结果目录
│   └── settings.json         # Hook 配置
│
├── .pipeline/                # 运行时状态和日志（自动生成）
├── .trae/                    # Trae 配置和技能
│
└── （业务代码）               # 正式项目代码放这里
```

## 工作流程（全自动）

1. **Claude Code 写设计稿** → Hook 自动生成 `task-XXX-pending.json`
2. **pipeline.py 检测到 pending** → 通知 Trae
3. **Trae 工程师编码** → 生成 `task-XXX-done.json`
4. **claude-watcher 检测到 done** → 自动调用 `claude -p` 触发审核
5. **Claude Code 审核** → 生成 `task-XXX-review.json`
6. **Hook 自动生成 review-notice.json** → trae-watcher 通知 Trae 修复或结束

## 注意事项

- 协作机制文件统一在 `.agent-pipeline/` 目录，与业务代码分离
- 管道通过文件轮询工作（每 3 秒检查一次），无需额外依赖
- 任务状态通过 `.pipeline/state.json` 持久化，重启后不会重复触发
- 日志在 `.pipeline/*.log` 中，可用 `.agent-pipeline/restart.sh logs` 查看
