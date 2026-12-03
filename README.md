# 个人账单管理工作台后端（Bill Manager）

## 项目简介

基于 **FastAPI + SQLAlchemy + MySQL** 构建的多用户个人账单管理后端服务，支持用户认证、账单管理、多维度统计与月度分类预算追踪，并作为后续 **个人账单 AI Agent** 调用的稳定业务后端。

## 技术栈

- **Python**：3.12
- **Web 框架与服务器**：FastAPI、Uvicorn
- **ORM 与数据库**：SQLAlchemy 2.x、MySQL（PyMySQL）
- **数据校验与序列化**：Pydantic v2
- **安全与认证**：`pwdlib[argon2]`（密码哈希）、`PyJWT`（HS256 JWT 访问令牌）
- **自动化测试**：`pytest`、`httpx`（FastAPI `TestClient`）

## 项目结构

```text
bill-manager/
├── main.py                  # FastAPI 应用入口、路由挂载与健康检查
├── database.py              # 数据库连接配置、Engine、SessionLocal 与 Base
├── models.py                # ORM 数据模型（User、Transaction、Budget）
├── schemas.py               # Pydantic 输入输出校验与响应模型
├── security.py              # Argon2 密码哈希/验证、JWT 签发与解码
├── dependencies.py          # FastAPI Depends 公共依赖（HTTPBearer + get_current_user）
├── routers/
│   ├── auth.py              # 注册、登录、当前用户信息与显示名更新
│   ├── transactions.py      # 账单 CRUD、筛选分页、分类与按月统计
│   └── budgets.py           # 预算 CRUD、支出汇总与超支计算
├── scripts/
│   ├── check_connection.py  # 检查 MySQL 连接
│   └── create_tables.py     # 初始化数据表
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

除健康检查、注册和登录外，其余接口均需在请求头携带 `Authorization: Bearer <access_token>`。

| 模块 | 方法 | 路径 | 说明 |
|---|---|---|---|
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

## 安全与数据隔离设计

- **密码安全**：使用 `pwdlib[argon2]` 生成带随机盐的哈希，数据库不存明文，接口响应不返回 `password_hash`。
- **认证与令牌**：使用 HS256 签发 JWT（`sub` + `exp`），通过 `HTTPBearer` 与 `Depends(get_current_user)` 统一校验签名、有效期与用户有效性。
- **数据隔离与防越权**：`transactions` 与 `budgets` 均通过 `user_id` 外键归属用户；单条资源操作校验归属，他人记录与不存在记录统一返回 `404`。
- **预算唯一约束与支出隔离**：`budgets` 表使用 `(user_id, month, category)` 组合唯一约束，不同用户互不冲突；预算支出汇总按 `user_id` 过滤，确保不会混入他人账单。

## 本地运行（Windows PowerShell）

1. **创建虚拟环境并安装依赖**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. **配置环境变量**

   复制 `.env.example` 为 `.env`，并填写本机 MySQL 密码及随机 `JWT_SECRET_KEY`：

   ```powershell
   Copy-Item .env.example .env
   ```

3. **准备 MySQL 数据库并建表**

   在 MySQL 中创建开发库 `bill_manager`（如需运行测试，另建测试库 `bill_manager_test`），随后执行：

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.check_connection
   .\.venv\Scripts\python.exe -m scripts.create_tables
   ```

4. **启动后端服务**

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8001
   ```

   启动后可访问交互式接口文档：<http://127.0.0.1:8001/docs>

## 自动化测试

测试通过 `tests/conftest.py` 强制切换到独立测试数据库 `bill_manager_test` 与独立测试密钥，并在每个测试前后通过 `autouse` fixture 自动清理测试表数据，不影响开发库数据。

运行完整测试套件（共 14 个集成测试）：

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
