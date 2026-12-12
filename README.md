# TaskHive

一个用来学习 Python 的分布式任务调度平台（简化版 Celery + Airflow），由我自己从零编写。

## 目录

| 路径 | 内容 |
|---|---|
| `docs/taskhive_design.md` | TaskHive 设计文档 |
| `docs/taskhive_roadmap.md` | TaskHive 开发路线图（里程碑 + 验收标准） |
| `docs/taskhive_bagu_map.md` | TaskHive 关联八股清单（对照小林 23 套题库精确题号） |
| `docs/bagu_30day_plan.md` | 30 天八股攻坚打卡计划（带项目挂钩详解） |
| `docs/v0_tasks.md` | v0 单机版开发任务单（Task 1 ~ Task 8） |
| `docs/python_learning_plan.md` | Python 学习计划（8 周） |
| `learn/` | 学习阶段的练习代码 |
| `src/taskhive/` | TaskHive 项目代码 |

## 常用命令

```bash
uv sync          # 安装依赖
uv run pytest    # 运行测试
```

## 项目进度

- [ ] v0 单机版：`@app.task` 注册任务，线程池异步执行
- [ ] v1 跨进程：Redis 队列 + 独立 Worker
- [ ] v2 DAG：`a >> b >> c`
- [ ] v3 持久化 + REST API
- [ ] v4 容错：心跳、故障转移、重试、超时
- [ ] v5 定时 + 调度器高可用
- [ ] v6 工程化：故障注入测试、压测、Docker
