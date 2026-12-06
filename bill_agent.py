import json
import os
from datetime import date

import httpx
from dotenv import load_dotenv
from openai import DefaultHttpxClient, OpenAI

from rag_helper import search_finance_knowledge

load_dotenv()

BACKEND_URL = "http://127.0.0.1:8001"
LLM_MODEL = os.environ["LLM_MODEL"]

llm_client = OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.environ["LLM_BASE_URL"],
    http_client=DefaultHttpxClient(trust_env=False),
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_transaction",
            "description": "新增一笔个人账单记录",
            "parameters": {
                "type": "object",
                "properties": {
                    "amount": {
                        "type": "number",
                        "description": "账单金额，必须大于 0",
                    },
                    "category": {
                        "type": "string",
                        "description": "账单分类，例如 餐饮、交通、学习、购物",
                    },
                    "occurred_on": {
                        "type": "string",
                        "description": "消费日期，格式为 YYYY-MM-DD",
                    },
                    "note": {
                        "type": "string",
                        "description": "账单备注，可选",
                    },
                },
                "required": ["amount", "category", "occurred_on"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_transactions",
            "description": "查询当前用户的账单列表，支持按分类和起止日期筛选",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "按分类筛选，可选",
                    },
                    "start_date": {
                        "type": "string",
                        "description": "开始日期，格式为 YYYY-MM-DD，可选",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "结束日期，格式为 YYYY-MM-DD，可选",
                    },
                    "page": {
                        "type": "integer",
                        "description": "页码，默认为 1",
                    },
                    "page_size": {
                        "type": "integer",
                        "description": "每页条数，默认为 10",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_transaction",
            "description": "修改一笔已存在的个人账单记录（全量覆盖，需传入修改后的完整字段；调用前必须先查到原账单并获得用户明确确认）",
            "parameters": {
                "type": "object",
                "properties": {
                    "transaction_id": {
                        "type": "integer",
                        "description": "要修改的账单编号（由查询接口获取，不要向用户展示）",
                    },
                    "amount": {
                        "type": "number",
                        "description": "修改后的账单金额，必须大于 0",
                    },
                    "category": {
                        "type": "string",
                        "description": "修改后的账单分类，例如 餐饮、交通、学习、购物",
                    },
                    "occurred_on": {
                        "type": "string",
                        "description": "修改后的消费日期，格式为 YYYY-MM-DD",
                    },
                    "note": {
                        "type": "string",
                        "description": "修改后的账单备注，可选",
                    },
                },
                "required": ["transaction_id", "amount", "category", "occurred_on"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_transaction",
            "description": "删除一笔已存在的个人账单记录（高风险操作，调用前必须先查到原账单并获得用户明确确认）",
            "parameters": {
                "type": "object",
                "properties": {
                    "transaction_id": {
                        "type": "integer",
                        "description": "要删除的账单编号（由查询接口获取，不要向用户展示）",
                    },
                },
                "required": ["transaction_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_category_stats",
            "description": "获取每个种类的账单的总金额和账单数",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "开始日期，格式为 YYYY-MM-DD，可选",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "结束日期，格式为 YYYY-MM-DD，可选",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_month_stats",
            "description": "按月份汇总当前用户的消费总金额和账单笔数，支持按起止月份筛选",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_month": {
                        "type": "string",
                        "description": "开始月份，格式为 YYYY-MM，可选",
                    },
                    "end_month": {
                        "type": "string",
                        "description": "结束月份，格式为 YYYY-MM，可选",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_budget",
            "description": "新增一笔个人预算记录",
            "parameters": {
                "type": "object",
                "properties": {
                    "amount": {
                        "type": "number",
                        "description": "预算金额，必须大于 0",
                    },
                    "category": {
                        "type": "string",
                        "description": "预算分类，例如 餐饮、交通、学习、购物",
                    },
                    "month": {
                        "type": "string",
                        "description": "预算月份，格式为 YYYY-MM",
                    },
                },
                "required": ["amount", "category", "month"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_budgets",
            "description": "查询当前用户的预算与支出列表，支持按月份筛选",
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": "string",
                        "description": "月份，格式为 YYYY-MM，可选",
                    },
                    "page": {
                        "type": "integer",
                        "description": "页码，默认为 1",
                    },
                    "page_size": {
                        "type": "integer",
                        "description": "每页条数，默认为 10",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_budget",
            "description": "修改一笔已存在的个人预算记录（全量覆盖，需传入修改后的完整字段；调用前必须先查到原预算记录并获得用户明确确认）",
            "parameters": {
                "type": "object",
                "properties": {
                    "budget_id": {
                        "type": "integer",
                        "description": "要修改的预算编号（由查询接口获取，不要向用户展示）",
                    },
                    "amount": {
                        "type": "number",
                        "description": "修改后的预算金额，必须大于 0",
                    },
                    "category": {
                        "type": "string",
                        "description": "修改后的预算分类，例如 餐饮、交通、学习、购物",
                    },
                    "month": {
                        "type": "string",
                        "description": "修改后的预算月份，格式为 YYYY-MM",
                    },
                },
                "required": ["budget_id", "amount", "category", "month"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_budget",
            "description": "删除一笔已存在的个人预算记录（高风险操作，调用前必须先查到原预算记录并获得用户明确确认）",
            "parameters": {
                "type": "object",
                "properties": {
                    "budget_id": {
                        "type": "integer",
                        "description": "要删除的预算编号（由查询接口获取，不要向用户展示）",
                    },
                },
                "required": ["budget_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_finance_knowledge",
            "description": "检索本地个人记账分类规范、50/30/20 预算分配原则、超支排查与月度财务复盘知识库。在不确定消费分类（如奶茶、爆米花、网课、技术书等）或需要理财、预算分配与超支建议时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "检索关键词或问题，例如 '奶茶 爆米花 分类'、'50/30/20 预算分配'、'超支排查'",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "返回最相关的知识片段数量，默认为 3",
                    },
                },
                "required": ["query"],
            },
        },
    },
]


def login(account: str, password: str) -> str:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.post(
            f"{BACKEND_URL}/auth/login",
            json={"account": account, "password": password},
        )

    if response.status_code != 200:
        raise RuntimeError(f"登录失败（{response.status_code}）：{response.text}")

    return response.json()["access_token"]


def register(account: str, password: str) -> str:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.post(
            f"{BACKEND_URL}/auth/register",
            json={"account": account, "password": password},
        )

    if response.status_code != 201:
        raise RuntimeError(f"注册失败（{response.status_code}）：{response.text}")

    return response.json()["access_token"]


def create_transaction(
    token: str,
    amount: float,
    category: str,
    occurred_on: str,
    note: str = "",
) -> dict:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.post(
            f"{BACKEND_URL}/transactions",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "amount": amount,
                "category": category,
                "occurred_on": occurred_on,
                "note": note,
            },
        )

    if response.status_code == 201:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def list_transactions(
    token: str,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    page: int = 1,
    page_size: int = 10,
) -> dict:
    params: dict[str, str | int] = {
        "page": page,
        "page_size": page_size,
    }
    if category is not None:
        params["category"] = category
    if start_date is not None:
        params["start_date"] = start_date
    if end_date is not None:
        params["end_date"] = end_date

    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.get(
            f"{BACKEND_URL}/transactions",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )

    if response.status_code == 200:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def update_transaction(
    token: str,
    transaction_id: int,
    amount: float,
    category: str,
    occurred_on: str,
    note: str = "",
) -> dict:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.put(
            f"{BACKEND_URL}/transactions/{transaction_id}",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "amount": amount,
                "category": category,
                "occurred_on": occurred_on,
                "note": note,
            },
        )

    if response.status_code == 200:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def delete_transaction(
    token: str,
    transaction_id: int,
) -> dict:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.delete(
            f"{BACKEND_URL}/transactions/{transaction_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

    if response.status_code == 204:
        return {"deleted": True}

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def get_category_stats(
    token: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    params: dict[str, str | int] = {}
    if start_date is not None:
        params["start_date"] = start_date
    if end_date is not None:
        params["end_date"] = end_date

    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.get(
            f"{BACKEND_URL}/transactions/stats/by-category",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )

    if response.status_code == 200:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def get_month_stats(
    token: str,
    start_month: str | None = None,
    end_month: str | None = None,
) -> dict:
    params: dict[str, str] = {}
    if start_month is not None:
        params["start_month"] = start_month
    if end_month is not None:
        params["end_month"] = end_month

    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.get(
            f"{BACKEND_URL}/transactions/stats/by-month",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )

    if response.status_code == 200:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def create_budget(
    token: str,
    amount: float,
    category: str,
    month: str,
) -> dict:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.post(
            f"{BACKEND_URL}/budgets",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "amount": amount,
                "category": category,
                "month": month,
            },
        )

    if response.status_code == 201:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def list_budgets(
    token: str,
    month: str | None = None,
    page: int = 1,
    page_size: int = 10,
) -> dict:
    params: dict[str, str | int] = {
        "page": page,
        "page_size": page_size,
    }
    if month is not None:
        params["month"] = month

    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.get(
            f"{BACKEND_URL}/budgets",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )

    if response.status_code == 200:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def update_budget(
    token: str,
    budget_id: int,
    amount: float,
    category: str,
    month: str,
) -> dict:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.put(
            f"{BACKEND_URL}/budgets/{budget_id}",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "amount": amount,
                "category": category,
                "month": month,
            },
        )

    if response.status_code == 200:
        return response.json()

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def delete_budget(
    token: str,
    budget_id: int,
) -> dict:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.delete(
            f"{BACKEND_URL}/budgets/{budget_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

    if response.status_code == 204:
        return {"deleted": True}

    return {
        "error": True,
        "status_code": response.status_code,
        "detail": response.text,
    }


def create_initial_messages() -> list:
    today_text = date.today().strftime("%Y-%m-%d")
    month_text = date.today().strftime("%Y-%m")
    return [
        {
            "role": "system",
            "content": (
                f"你是个人账单助手，今天日期是 {today_text}，当前月份是 {month_text}。"
                "用户要记录一笔新消费时请调用 create_transaction 记账；"
                "想查看账单明细时请调用 list_transactions 查询（如果总条数 total 大于当前页条数，请明确提醒用户还有更多记录）；"
                "用户想修改账单时，必须先调用 list_transactions 找到原记录，只向用户复述日期、分类、金额、备注和将要修改的内容（不要把数据库 id 暴露给用户），征得用户明确确认后，再调用 update_transaction 执行修改（未修改的字段请保留原值）。"
                "用户想删除账单时，必须先调用 list_transactions 找到原记录，只向用户复述日期、分类、金额和备注（不要把数据库 id 暴露给用户），征得用户明确确认后，再调用 delete_transaction 执行删除。"
                "想按分类统计总金额和笔数时请调用 get_category_stats；"
                "想按月份统计总金额和笔数时请调用 get_month_stats。"
                "用户想设置或新增预算时请调用 create_budget；"
                "用户想查看预算与对应的支出明细时请调用 list_budgets 查询（如果总条数 total 大于当前页条数，请明确提醒用户还有更多记录）。"
                "用户想修改预算时，必须先调用 list_budgets 找到原记录，只向用户复述月份、分类、金额和将要修改的内容（不要把数据库 id 暴露给用户），征得用户明确确认后，再调用 update_budget 执行修改（未修改的字段请保留原值）。"
                "用户想删除预算时，必须先调用 list_budgets 找到原记录，只向用户复述月份、分类、金额（不要把数据库 id 暴露给用户），征得用户明确确认后，再调用 delete_budget 执行删除。"
                "用户请求推荐预算或询问预算怎么定合理时，请先调用 get_month_stats、get_category_stats 和 list_budgets 了解历史消费与现有预算，按分类给出合理的预算建议金额并说明理由，只有在征得用户明确同意后，才调用 create_budget 或 update_budget 写入。"
                "用户请求生成今日或本月财务复盘报告时，请综合调用 list_transactions、get_category_stats 和 list_budgets，按以下结构输出简洁清晰的报告：1）消费概览与分类排行；2）预算执行进度与超支预警；3）1～2 条具体的消费改进建议。"
                "当遇到不确定消费该归入哪个分类（例如奶茶、甜品、爆米花、网课、技术书、数码配件等），或用户询问分类规范、预算分配原则、超支排查与理财建议时，请先调用 search_finance_knowledge 检索本地知识库，并严格按照知识库规则记账或回复。"
                "所有金额和记录必须以工具返回为准，再用简洁的中文回复结果。"
            ),
        }
    ]


def ask_agent(token: str, messages: list, user_text: str) -> str:
    messages.append({"role": "user", "content": user_text})

    for _ in range(5):
        response = llm_client.chat.completions.create(
            model=LLM_MODEL,
            messages=messages,
            tools=TOOLS,
        )
        assistant_message = response.choices[0].message

        if not assistant_message.tool_calls:
            messages.append(assistant_message)
            if assistant_message.content is None:
                return ""
            return assistant_message.content

        messages.append(assistant_message)

        for tool_call in assistant_message.tool_calls:
            raw_arguments = tool_call.function.arguments
            if raw_arguments:
                arguments = json.loads(raw_arguments)
            else:
                arguments = {}

            if tool_call.function.name == "create_transaction":
                result = create_transaction(token=token, **arguments)
            elif tool_call.function.name == "list_transactions":
                result = list_transactions(token=token, **arguments)
            elif tool_call.function.name == "update_transaction":
                result = update_transaction(token=token, **arguments)
            elif tool_call.function.name == "delete_transaction":
                result = delete_transaction(token=token, **arguments)
            elif tool_call.function.name == "get_category_stats":
                result = get_category_stats(token=token, **arguments)
            elif tool_call.function.name == "get_month_stats":
                result = get_month_stats(token=token, **arguments)
            elif tool_call.function.name == "create_budget":
                result = create_budget(token=token, **arguments)
            elif tool_call.function.name == "list_budgets":
                result = list_budgets(token=token, **arguments)
            elif tool_call.function.name == "update_budget":
                result = update_budget(token=token, **arguments)
            elif tool_call.function.name == "delete_budget":
                result = delete_budget(token=token, **arguments)
            elif tool_call.function.name == "search_finance_knowledge":
                result = search_finance_knowledge(**arguments)
            else:
                result = {
                    "error": True,
                    "detail": f"未知工具：{tool_call.function.name}",
                }

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    return "工具调用次数过多，请把需求说得更具体一些。"


if __name__ == "__main__":
    print("=== 个人账单 AI Agent（全功能 + 智能分析）===")
    choice = input("请选择操作（1 登录 / 2 注册，默认 1）：").strip()
    account = input("请输入账号（3～39 位英文字母和数字）：").strip()
    password = input("请输入密码（8～15 位英文字母和数字）：").strip()

    if choice == "2":
        user_token = register(account, password)
    else:
        user_token = login(account, password)

    print("登录成功！（输入“清空”重置对话，输入“退出”结束）。")
    messages = create_initial_messages()

    while True:
        user_input = input("\n你：").strip()
        if not user_input:
            continue
        if user_input in ("reset", "清空"):
            messages = create_initial_messages()
            print("已清空对话历史。")
            continue
        if user_input in ("exit", "quit", "退出"):
            print("再见！")
            break

        reply = ask_agent(user_token, messages, user_input)
        print(f"Agent：{reply}")
