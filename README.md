# 留卷 · 社区档案馆保留与处置编目

北埠社区档案馆有 1 名主管、3 名编目员和一组外聘审计员。入库清单来自活动秘书组和馆务理事处，保管员以前用 `北埠移交登记.csv` 登记纸质档案盒，用共享表里的备注跟踪保留令，再凭各自抄录的标签签发交接。搜索相似历史盒困难，保留令不能自动覆盖新入库盒，部分签署会让外运清单和实体封签不一致。

留卷接收档案系列、馆内闭卷日期、盒位与实物封签。编目员可用既有验证样本获得类别建议，主管按封签签署同系列处置交接清单。仓储接收签名、封签及交接引用，可以逐盒确认。馆内周期和演示材料均为合成，没有连接真实档案销毁系统。

## 快速启动

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl -fsS http://localhost:18432/health
```

- 网关 18432、FastAPI 19432、PostgreSQL 17932。OpenAPI 在 `/openapi.json`。
- 技术栈为 Python、FastAPI、scikit-learn、psycopg、PostgreSQL、Redis、Nginx。五个容器分别负责网关、HTTP API、后台分类、事实表及心跳服务。
- 本地开发可从 `backend` 安装 `requirements.txt`，设置数据库及 Redis 连接后运行 `uvicorn main:app` 与 `python -m core.queue_worker`。
- 环境变量见 `.env.example`。`SEED_DEMO=true` 自动安装演示账号、2 个档案系列、3 盒和 18 个核准训练样本。使用自然键插入，重复播种保留已记录的业务数据。
- `backend/domain/` 按入库、样本训练、保留令和交接编目划分。`backend/migrations/` 保存表、约束和索引。`backend/core/` 提供用户、事务、审计和 worker。
- JWT 通过 `POST /auth/login` 获取，后续请求附上 `Authorization: Bearer <token>`。公开入口为健康检查及 OpenAPI。
- 采用 MIT License。

| 角色 | 演示账号 / 密码 | 工作入口 |
|---|---|---|
| 主管 `admin` | `admin` / `admin-wangxu-demo` | 建系列，核验训练例，发起和解除保留令，独立签派清单 |
| 编目员 `operator` | `operator` / `operator-wangxu-demo` | 入库登记、触发文本模型、提交和撤回复核提议 |
| 审计员 `viewer` | `viewer` / `viewer-wangxu-demo` | 查询系列、盒、保留令及清单，核对封签 |

## 当班剧本

1. 09:05 打开 `NQ-EVENT` 的入库清点，确认 `NQ-EVENT-A` 在西库一层 A-11、`NQ-EVENT-B` 在 A-12。
2. 09:15 核对旧的闭卷日期 2018-03-08、2019-07-18 及两枚封签 `NQ-SEAL-A`、`NQ-SEAL-B`。
3. 09:30 检查 `GET /catalog/coverage` 后，对 2 盒分别提交评估并轮询 `GET /jobs/{id}`，按建议使用内部短周期。
4. 09:45 编目员用两条评估提交各盒的处置提议。对已安装的 `NQ-FOUND-A` 检查永久类无法进入处置。
5. 10:10 主管登记跨盒的活动系列保留令，同时为 B 盒登记专项复核令。尝试签两盒交接时系统返回涵盖范围及在效保留令编号。
6. 11:00 接到系列移交复核完成通知，录入系列令解除说明。B 盒专项令仍会阻断整张清单，A 盒的提议继续处于待签。
7. 13:30 专项附件回馆后录入专项解令，使用 `北埠外运清点-11.csv` 对应的交接引用、两个档案盒和封签签署清单。
8. 15:00 审计员用清单编号核对逐盒封签，状态应为 `signed`，原提议不能撤回或进入第二张清单。

## 短期建议抽查与永久错判估算

主管想估计一批短期处置建议里有多少盒其实应永久留存。抽查只覆盖现行、未撤回且未上交接清单的 `short` 提议，逐盒读取对应评估的 `permanent` 得分作为依据。

- 开一批抽查 `POST /audits/batches`：在入选盒中抽两盒开验，不足两盒则全查。入选机会随永久得分提高，但每盒不低于均匀抽签的一半（`0.5 × 2/N`，确定性下限），且不超过 1。权重取 `w_i = clip(c·score_i, 下限, 1)`，二分求 `c` 使权重和恰为抽样数。
- 抽签用累计权重上的系统抽样，两个起点间隔 1，因此每盒真实入选概率恰好等于其权重；抽签完全确定性，两位审计员同时提交领到同一张清单、同一组入选机会和代表权重。
- 两位审计员各自对清单上的每盒提交开验记录 `POST /audits/batches/{batch_no}/boxes/{accession}/reviews`，晚到的记录仍归原批；同一评审对同一盒只能记一次。
- 只有清单上每盒都收齐约定份数（默认 2）的开验记录后才出估算。一盒只有在所有评审都认定 `permanent` 时才算错判；评审分歧不计错判。
- 估算用 Horvitz–Thompson：每个错判盒按当初入选机会折算，代表盒数为 `1/入选概率`，逐盒在 `sampled_lines` 写明，合计写入 `estimated_misclassifications`。批次一经 `reported` 即拒绝新增开验记录。
- 批次与逐盒概率、开验记录由 `050_audit_sampling.sql` 建表，算法在 `domain/audit_sampling.py`，流程在 `domain/audits.py`。

## 模型、状态及政策

输入为摘要文本和来自馆内已复核历史的类别标签，支持中文与英语文本。NFKC 归一、英文词计数及中文相邻字对产生稀疏特征，以 `MultinomialNB(alpha=1)` 拟合。验证例按编号排序供训练，并保存数据 SHA-256、各类概率及命中词数。每类至少 3 例，模型置信低于 0.60、零词命中或人工改变类别时，提议须带足够的人工复核说明。模型建议随训练样本变化，每次计算保留自己的证据快照。

`Retention` 指内部流程使用的 `short`（闭卷后 2 年）、`extended`（5 年）和 `permanent`（永久排除在处置外），由 `retention_policy.py`、样本与评估迁移、提议迁移和类别输入模型约束。二月末的闰日采用目标年的二月末。处置状态 `shelved`、`proposed`、`signed` 由 `DispositionState` 和 `proposals.py` 根据现行提议与签署清单导出。保留令通过解除时间标记状态，其原始理由与解除说明都留存。

主管与编目员必须是不同身份。同一系列的保留、解除、签署和提议都以系列行维持原子性。任何一箱未到期、受保留令覆盖、非同系列或缺少待签提议时，整张签署拒绝。成功的事务同时写入清单头和所有所列封签。

## 目录结构

```text
├── backend/                 FastAPI 应用、业务处理和后台任务
│   ├── main.py              应用入口，注册 API 路由并在启动时执行数据库迁移
│   ├── Dockerfile           构建 API 和 worker 共用的 Python 镜像
│   ├── requirements.txt     Python 依赖清单
│   ├── core/                运行配置、权限、数据库、审计与任务队列
│   │   ├── config.py        读取数据库、Redis 和应用运行配置
│   │   ├── auth_routes.py   登录和身份查询接口
│   │   ├── jobs.py          后台任务入队与状态查询
│   │   └── queue_worker.py  从 PostgreSQL 取任务，执行后记录结果并更新 Redis 心跳
│   ├── domain/              档案盒入库、类别建议、保留令、抽查估算与逐盒处置
│   │   ├── routes.py        业务 API 的路由入口
│   │   ├── accessions.py    登记档案系列、库位和封签
│   │   ├── text_model.py    根据样本生成档案类别建议
│   │   ├── holds.py         登记和检查档案保留令
│   │   ├── audit_sampling.py 固定两盒的加权抽样、入选下限与 HT 代表权重
│   │   ├── audits.py        开抽查批次、收齐开验记录并折算永久错判估算
│   │   ├── audit_routes.py  抽查批次与开验记录接口
│   │   ├── manifests.py     生成处置交接清单并记录逐盒确认
│   │   ├── tasks.py         为 worker 注册本项目的异步任务
│   │   └── seed.py          准备业务演示数据
│   ├── migrations/          按编号执行的 PostgreSQL 迁移，覆盖档案入库、类别学习、保留令和处置凭据
│   │   └── 001_core.sql     创建账号、审计事件和任务队列表
│   └── scripts/             演示环境初始化命令
│       └── seed_demo.py     初始化演示账号并导入业务样例
├── gateway/                 Nginx 网关配置
│   └── default.conf         转发 HTTP 请求到 API，并限制登录频率
├── .env.example             本地启动所需的环境变量示例
└── docker-compose.yml       编排网关、API、worker、PostgreSQL 与 Redis
```
