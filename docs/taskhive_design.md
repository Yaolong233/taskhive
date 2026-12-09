# TaskHive：分布式任务调度平台

> 一个简化版的 **Celery + Airflow**：用 Python 代码定义带依赖关系的任务流（DAG），调度器按依赖关系和定时规则分发任务，多台机器上的 Worker 并行执行，宕机自动转移，失败自动重试。

## 1. 为什么这个项目好

| 角度 | 说明 |
|---|---|
| **稀缺** | 大多数实习生做的是"某某管理系统"；能自己写调度系统的人很少 |
| **学 Python 学得深** | 装饰器、运算符重载、`asyncio`、多进程、信号、序列化、动态导入……都是写这个系统必须用到的，比写 CRUD 能学到更多 |
| **分布式核心问题都有** | 任务分发、确认机制、心跳与故障检测、选主、幂等、重试——面试官最爱问 |
| **与 Java 项目互补** | 抢票讲**交易并发**，这个讲**分布式协调与容错** |
| **能演示** | 启动 3 个 Worker，手动 kill 掉一个，任务自动转移到其他 Worker 继续跑——现场展示很有说服力 |

---

## 2. 用户视角：怎么用

```python
from taskhive import TaskHive

app = TaskHive(broker="redis://localhost:6379")

@app.task(retries=3, timeout=60)
def extract(date: str) -> list[dict]:
    ...

@app.task
def transform(rows: list[dict]) -> list[dict]:
    ...

@app.task
def load(rows: list[dict]) -> None:
    ...

# 用 >> 定义依赖：extract 完成后执行 transform，再执行 load
with app.workflow("daily_report", schedule="0 2 * * *") as wf:
    extract >> transform >> load
```

```bash
taskhive worker --concurrency 4      # 启动 Worker（可以在多台机器上启动多个）
taskhive scheduler                   # 启动调度器
taskhive run daily_report            # 手动触发一次
```

> [!NOTE]
> `@app.task` 是**装饰器**，`>>` 是通过 `__rshift__` 实现的**运算符重载**，`with` 用的是**上下文管理器**。这些都是 Python 进阶知识，面试问"你对 Python 掌握得怎么样"时，可以直接拿这段代码举例。

---

## 3. 系统架构

```mermaid
flowchart LR
    SDK["Python SDK / CLI"] --> API["API Server (FastAPI)"]
    API --> PG[("PostgreSQL 元数据")]
    S1["Scheduler 主"] --> PG
    S2["Scheduler 备"] -. "选主失败时待命" .-> R
    S1 -- "Redis 锁选主" --> R[("Redis")]
    S1 -- "就绪任务入队" --> B["Redis Streams 任务队列"]
    B --> W1["Worker 1"]
    B --> W2["Worker 2"]
    B --> W3["Worker 3"]
    W1 & W2 & W3 -- "心跳 / 结果" --> R
    W1 & W2 & W3 -- "状态回写" --> PG
```

| 组件 | 职责 |
|---|---|
| **SDK / CLI** | 定义任务和工作流，注册到服务端，启动 Worker |
| **API Server** | 工作流管理、触发运行、查询状态和日志、Worker 列表、统计指标 |
| **Scheduler** | 定时触发（cron），解析 DAG，把依赖已满足的任务放入队列；多实例部署，通过 Redis 锁**选主**，主节点挂了备节点接管 |
| **Broker** | Redis Streams + 消费者组：支持 ACK 确认，未确认的任务可以被重新认领 |
| **Worker** | 拉取任务并执行，控制并发数，处理超时，定期发送心跳，上报结果 |

---

## 4. 核心机制（面试亮点）

### 4.1 任务状态机

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> queued: 上游全部成功
    pending --> upstream_failed: 上游失败
    queued --> running: Worker 领取
    running --> success
    running --> failed
    running --> timeout
    failed --> retrying: 剩余重试次数 > 0
    timeout --> retrying
    retrying --> queued: 退避时间到
    running --> queued: Worker 心跳丢失，任务被回收
    queued --> cancelled
    running --> cancelled
```

状态变更使用**乐观锁**（`UPDATE ... WHERE status = 旧状态`），防止两个节点同时修改同一个任务。

### 4.2 DAG 调度
- 注册时检测**环**（拓扑排序），有环就拒绝
- 任务完成后检查下游任务：所有上游都成功才入队
- 上游的返回值可以作为下游的输入参数（结果存在 Redis 或数据库里）

### 4.3 可靠执行与故障转移
- **至少执行一次**：Worker 执行完才 ACK；Worker 中途挂掉，任务留在 Pending 列表里
- **心跳检测**：Worker 每 5 秒上报心跳；超过 30 秒没有心跳就判定死亡，它手上的任务由 `XAUTOCLAIM` 回收并重新分配
- **幂等**：每次执行有唯一的 `attempt_id`，结果重复上报时直接忽略
- **重试**：指数退避加随机抖动，超过最大次数进入死信队列
- **超时**：子进程执行任务，超时就终止进程

### 4.4 调度器高可用
- 多个 Scheduler 用 Redis `SET NX PX` 抢锁，抢到的当主节点，定期续期
- 主节点挂掉、锁过期后，备节点自动接管
- 讨论点：时钟漂移、GC 停顿导致"脑裂"时怎么办（fencing token）

### 4.5 可观测性
- 任务日志实时收集，可以通过 API 查看
- Prometheus 指标：队列积压量、任务耗时分布、成功率、在线 Worker 数
- （可选）一个简单的 Web 面板，展示 DAG 图和运行状态

---

## 5. 数据库设计

```mermaid
erDiagram
    WORKFLOW ||--o{ TASK_DEF : "包含"
    WORKFLOW ||--o{ WORKFLOW_RUN : "运行"
    WORKFLOW_RUN ||--o{ TASK_INSTANCE : "包含"
    TASK_DEF ||--o{ TASK_INSTANCE : "实例化"
    TASK_INSTANCE ||--o{ TASK_ATTEMPT : "尝试"
    WORKER ||--o{ TASK_ATTEMPT : "执行"
    WORKFLOW {
        int id PK
        string name
        string cron
        bool enabled
        int version
    }
    TASK_DEF {
        int id PK
        int workflow_id FK
        string name
        string func_path
        int max_retries
        int timeout_sec
        json upstream_ids
    }
    WORKFLOW_RUN {
        int id PK
        int workflow_id FK
        string status
        string trigger_type
        datetime started_at
        datetime finished_at
    }
    TASK_INSTANCE {
        int id PK
        int run_id FK
        int task_def_id FK
        string status
        int try_count
        json result
    }
    TASK_ATTEMPT {
        string attempt_id PK
        int task_instance_id FK
        string worker_id FK
        string status
        text error
        datetime started_at
        datetime finished_at
    }
    WORKER {
        string id PK
        string hostname
        int concurrency
        datetime last_heartbeat
    }
```

---

## 6. 技术栈

| 用途 | 选型 |
|---|---|
| 语言 | Python 3.12（`uv` 管理） |
| API | FastAPI + Pydantic v2 |
| 数据库 | PostgreSQL + SQLAlchemy 2.0 + Alembic |
| 队列 / 协调 | Redis（Streams、分布式锁、心跳） |
| CLI | Typer |
| 定时表达式 | croniter |
| 测试 | pytest（含**故障注入测试**：随机杀死 Worker，验证任务不丢失） |
| 部署 | Docker Compose：api + scheduler×2 + worker×3 + postgres + redis |
| 监控 | prometheus-client（可选：Grafana） |

---

## 7. 目录结构

```
taskhive/
├── taskhive/
│   ├── sdk/          # TaskHive 类、@task 装饰器、>> DAG 语法
│   ├── cli.py        # taskhive worker / scheduler / run
│   ├── api/          # FastAPI 路由
│   ├── scheduler/    # cron 触发、DAG 解析、选主
│   ├── worker/       # 拉取、执行、心跳、超时
│   ├── broker/       # Redis Streams 封装（抽象接口，可替换）
│   ├── models/       # ORM
│   ├── schemas/
│   ├── core/         # 配置、日志、序列化
│   └── metrics.py
├── examples/         # 示例工作流（数据处理流水线等）
├── tests/
├── benchmarks/       # 吞吐量测试
├── docker-compose.yml
└── README.md
```

---

## 8. 开发路线（按"会基本语法"安排，约 10–12 周）

**核心原则：每个阶段都产出一个能跑的版本**，从单机版逐步演进到分布式。

| 版本 | 时间 | 新学的 Python 知识 | 产出 |
|---|---|---|---|
| **v0 单机玩具** | 1–2 周 | 函数是对象、**装饰器**、类、`queue`、`threading` | 单进程里 `@task` 注册函数，用线程池执行 |
| **v1 跨进程** | 1–2 周 | 序列化（JSON/pickle）、`importlib` 动态导入、Redis 客户端 | 任务放进 Redis，独立 Worker 进程取出执行 |
| **v2 DAG** | 1 周 | **运算符重载**、上下文管理器、图算法（拓扑排序） | `a >> b >> c` 按依赖顺序执行 |
| **v3 持久化 + API** | 2 周 | FastAPI、Pydantic、SQLAlchemy、`async/await` | 状态写入数据库，提供 REST API，CLI 触发 |
| **v4 容错** | 2 周 | `multiprocessing`、`signal`、超时控制 | 心跳、故障转移、重试、超时、死信队列 |
| **v5 定时 + 高可用** | 1 周 | `croniter`、分布式锁 | cron 触发、多 Scheduler 选主 |
| **v6 工程化** | 1–2 周 | pytest、Docker、Prometheus | 故障注入测试、压测数据、文档、演示视频 |

> [!IMPORTANT]
> 做到 **v4 就已经是一个能写进简历的完整项目**。v5、v6 是加分项，看时间安排。

> [!TIP]
> README 里放两样东西效果最好：①一张架构图；②一个 GIF——kill 掉 Worker 后任务自动转移。再加一行压测数据，例如"3 个 Worker 每秒处理 N 个任务"。

---

## 9. 面试时能讲的点

1. 任务怎么保证不丢？"至少一次"和"恰好一次"的区别，为什么"恰好一次"很难
2. Worker 宕机后怎么发现、怎么回收任务？心跳超时设多长，为什么
3. 为什么用 Redis Streams，而不是 List 或 Kafka？
4. 调度器怎么做高可用？Redis 分布式锁有什么缺陷（时钟漂移、锁过期）
5. 状态并发修改怎么处理？（乐观锁）
6. DAG 怎么检测环？拓扑排序的复杂度
7. Python 的 GIL 对 Worker 有什么影响？为什么执行任务用多进程而不是多线程？
8. 和 Celery、Airflow 相比，你的设计做了哪些简化和取舍？
