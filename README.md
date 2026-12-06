# 个人账单管理工作台与 AI Agent（Bill Manager）

## 项目简介

基于 **FastAPI + SQLAlchemy + MySQL + DeepSeek Function Calling** 构建的多用户个人账单管理后端与 AI Agent 工作台。支持用户认证、账单管理、多维度统计、月度分类预算追踪、自然语言智能记账/财务复盘，以及可直接在浏览器交互的双栏 Web 工作台与命令行终端入口。

## 技术栈

- **Python**：3.12
- **Web 框架与服务器**：FastAPI、Uvicorn
- **ORM 与数据库**：SQLAlchemy 2.x、MySQL（PyMySQL）
- **数据校验与序列化**：Pydantic v2
- **安全与认证**：`pwdlib[argon2]`（密码哈希）、`PyJWT`（HS256 JWT 访问令牌）
- **AI Agent 与大模型**：`openai` SDK、DeepSeek Function Calling、`httpx`
- **Web 展示界面**：原生 HTML / CSS / JavaScript 单页工作台（零外部依赖）
- **自动化测试**：`pytest`、`httpx`（FastAPI `TestClient`）

## 项目结构

```text
bill-manager/
├── main.py                  # FastAPI 应用入口、路由挂载、Web 工作台入口与健康检查
├── bill_agent.py            # 单文件 AI Agent（11 个工具：10 个业务工具 + 1 个轻量 RAG 检索 + 多轮记忆 + CLI）
├── rag_helper.py            # 纯 Python 轻量 RAG 检索（按标题切片 + 中文 2-gram + IDF 权重打分）
├── knowledge/
│   └── finance_guide.md     # 个人记账分类规范、50/30/20 预算原则与复盘知识库
├── database.py              # 数据库连接配置、Engine、SessionLocal 与 Base
├── models.py                # ORM 数据模型（User、Transaction、Budget）
├── schemas.py               # Pydantic 输入输出校验与响应模型
├── security.py              # Argon2 密码哈希/验证、JWT 签发与解码
├── dependencies.py          # FastAPI Depends 公共依赖（HTTPBearer + get_current_user）
├── routers/
│   ├── auth.py              # 注册、登录、当前用户信息与显示名更新
│   ├── transactions.py      # 账单 CRUD、筛选分页、分类与按月统计
│   ├── budgets.py           # 预算 CRUD、支出汇总与超支计算
│   └── agent.py             # AI Agent 对话接口（POST /agent/chat、POST /agent/reset）
├── static/
│   └── index.html           # 现代双栏 Web 工作台（登录注册 + 实时看板/分类占比/账单分页 + AI 对话）
├── scripts/
│   ├── check_connection.py  # 检查 MySQL 连接
│   ├── create_tables.py     # 初始化数据表
│   ├── check_llm.py         # 检查大模型连通性与 Function Calling
│   └── seed_demo_data.py    # 通过 HTTP API 一键写入演示账单与预算数据
├── tests/
│   ├── conftest.py          # 独立测试库配置与 autouse 清理 fixture
│   ├── test_auth.py         # 注册、登录、JWT 校验与显示名测试
│   ├── test_transactions.py # 账单 CRUD、统计与双用户越权测试
│   └── test_budgets.py      # 预算 CRUD、冲突、支出计算与双用户越权测试
├── .env.example             # 环境变量配置模板（不含真实密钥）
├── .gitignore               # Git 忽略规则（忽略 .env、.venv 等）
└── requirements.txt         # 项目依赖清单
```

## 核心接口一览

除网页入口、健康检查、注册和登录外，其余接口均需在请求头携带 `Authorization: Bearer <access_token>`。

| 模块 | 方法 | 路径 | 说明 |
|---|---|---|---|
| Web 工作台 | `GET` | `/` | 返回双栏个人账单 AI 工作台网页 |
| 健康检查 | `GET` | `/health` | 检查服务运行状态 |
| 认证与用户 | `POST` | `/auth/register` | 用户注册（201 + 自动返回 JWT） |
| 认证与用户 | `POST` | `/auth/login` | 用户登录（200 + JWT，失败返回 401） |
| 认证与用户 | `GET` | `/auth/me` | 获取当前登录用户信息（含 `display_name`） |
| 认证与用户 | `PATCH` | `/auth/me` | 局部更新当前用户 `display_name` |
| 账单管理 | `POST` | `/transactions` | 新增账单（自动绑定当前 `user_id`） |
| 账单管理 | `GET` | `/transactions` | 分页查询账单（支持分类、起止日期组合筛选） |
| 账单管理 | `GET` | `/transactions/{transaction_id}` | 获取单条账单详情 |
| 账单管理 | `PUT` | `/transactions/{transaction_id}` | 完整更新指定账单 |
| 账单管理 | `DELETE` | `/transactions/{transaction_id}` | 删除指定账单（204） |
| 账单统计 | `GET` | `/transactions/stats/by-category` | 按分类聚合统计（支持起止日期过滤） |
| 账单统计 | `GET` | `/transactions/stats/by-month` | 按月聚合统计（支持 `YYYY-MM` 起止月份） |
| 预算管理 | `POST` | `/budgets` | 新增月度分类预算（同用户同月同分类冲突返回 409） |
| 预算管理 | `GET` | `/budgets` | 分页查询预算（返回实际支出、剩余金额、使用率、是否超支） |
| 预算管理 | `PUT` | `/budgets/{budget_id}` | 更新指定预算 |
| 预算管理 | `DELETE` | `/budgets/{budget_id}` | 删除指定预算（204） |
| AI Agent | `POST` | `/agent/chat` | 发送自然语言消息，执行多轮工具调用并返回助手回复 |
| AI Agent | `POST` | `/agent/reset` | 清空当前用户的多轮对话记忆 |

## 安全与数据隔离设计

- **密码安全**：使用 `pwdlib[argon2]` 生成带随机盐的哈希，数据库不存明文，接口响应不返回 `password_hash`。
- **认证与令牌**：使用 HS256 签发 JWT（`sub` + `exp`），通过 `HTTPBearer` 与 `Depends(get_current_user)` 统一校验签名、有效期与用户有效性。
- **数据隔离与防越权**：`transactions` 与 `budgets` 均通过 `user_id` 外键归属用户；单条资源操作校验归属，他人记录与不存在记录统一返回 `404`。
- **预算唯一约束与支出隔离**：`budgets` 表使用 `(user_id, month, category)` 组合唯一约束，不同用户互不冲突；预算支出汇总按 `user_id` 过滤，确保不会混入他人账单。

## AI Agent 核心能力与架构设计

- **HTTP + JWT 服务解耦**：Agent 不直接访问 MySQL，而是通过 `httpx` 携带当前用户 JWT 调用 FastAPI 业务接口，完整复用后端参数校验、状态码规范与多用户数据隔离。
- **11 个工具全接入（10 个业务工具 + 1 个 RAG 知识库工具）**：覆盖账单增删改查、分类统计、按月统计、预算增删改查，以及本地理财与记账规范知识库检索。
- **轻量级 Agentic RAG（纯 Python 零依赖）**：按 Markdown 二级标题切片，结合英文/数字词提取与中文 2-gram、IDF 稀有词权重与标题双倍加权检索本地理财与分类规范知识库，实现知识库规则与 MySQL 真实账单的联动推理。
- **原生 Function Calling + Agent Loop**：在 `for _ in range(5):` 循环中支持单轮并发点用与多轮先后接力，同时通过最大轮数上限防止无限调用死循环。
- **按用户隔离的多轮对话记忆**：`routers/agent.py` 使用 `user_sessions` 按 `current_user.id` 维护各自独立的对话上下文，互不串台。
- **高风险操作人工二次确认（Human-in-the-Loop）**：修改或删除账单/预算前，Agent 先查询原记录并向用户复述业务字段（不暴露数据库自增 `id`），征得明确同意后再执行写入。
- **多工具组合智能分析**：支持一次性组合多个查询工具生成「财务复盘报告与超支预警」，以及基于历史消费的「智能预算推荐」。
- **双交互入口**：同时支持浏览器 Web 工作台与命令行（CLI）交互调试。

## 本地运行（Windows PowerShell）

1. **创建虚拟环境并安装依赖**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. **配置环境变量**

   复制 `.env.example` 为 `.env`，并填写本机 MySQL 密码、随机 `JWT_SECRET_KEY`，以及大模型配置（`LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`）：

   ```powershell
   Copy-Item .env.example .env
   ```

3. **准备 MySQL 数据库并建表**

   在 MySQL 中创建开发库 `bill_manager`（如需运行测试，另建测试库 `bill_manager_test`），随后执行：

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.check_connection
   .\.venv\Scripts\python.exe -m scripts.create_tables
   .\.venv\Scripts\python.exe scripts\check_llm.py
   ```

4. **启动后端服务并打开 Web 工作台**

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8001
   ```

   - Web 工作台地址：<http://127.0.0.1:8001>
   - 交互式接口文档：<http://127.0.0.1:8001/docs>

5. **可选：写入演示数据或使用命令行模式**

   ```powershell
   # 按账号密码写入一套 2026-11 / 2026-12 演示账单与预算
   .\.venv\Scripts\python.exe scripts\seed_demo_data.py

   # 或使用纯命令行交互
   .\.venv\Scripts\python.exe bill_agent.py
   ```

## 自动化测试

测试通过 `tests/conftest.py` 强制切换到独立测试数据库 `bill_manager_test` 与独立测试密钥，并在每个测试前后通过 `autouse` fixture 自动清理测试表数据，不影响开发库数据。

运行完整测试套件（共 14 个集成测试）：

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
