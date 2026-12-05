import httpx

BACKEND_URL = "http://127.0.0.1:8001"

DEMO_TRANSACTIONS = [
    {"amount": 38.5, "category": "餐饮", "occurred_on": "2026-11-05", "note": "食堂晚餐与水果"},
    {"amount": 268.0, "category": "购物", "occurred_on": "2026-11-11", "note": "双十一买冬季卫衣"},
    {"amount": 89.0, "category": "学习", "occurred_on": "2026-11-16", "note": "买算法与后端技术书"},
    {"amount": 145.0, "category": "餐饮", "occurred_on": "2026-11-22", "note": "和室友聚餐火锅"},
    {"amount": 42.0, "category": "交通", "occurred_on": "2026-11-27", "note": "地铁与打车去实习宣讲会"},
    {"amount": 26.0, "category": "餐饮", "occurred_on": "2026-12-01", "note": "午餐黄焖鸡米饭"},
    {"amount": 18.0, "category": "交通", "occurred_on": "2026-12-02", "note": "地铁往返市中心"},
    {"amount": 320.0, "category": "购物", "occurred_on": "2026-12-03", "note": "买无线鼠标和键盘托"},
    {"amount": 59.0, "category": "学习", "occurred_on": "2026-12-04", "note": "购买网课资料"},
    {"amount": 78.0, "category": "娱乐", "occurred_on": "2026-12-05", "note": "周末看电影与奶茶"},
]

DEMO_BUDGETS = [
    {"month": "2026-12", "category": "购物", "amount": 250.0},
    {"month": "2026-12", "category": "交通", "amount": 100.0},
    {"month": "2026-12", "category": "娱乐", "amount": 150.0},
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


def seed_data(token: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    tx_count = 0
    budget_count = 0

    with httpx.Client(trust_env=False, timeout=10.0) as client:
        for item in DEMO_TRANSACTIONS:
            response = client.post(
                f"{BACKEND_URL}/transactions",
                headers=headers,
                json=item,
            )
            if response.status_code == 201:
                tx_count += 1
            else:
                print(f"账单写入失败（{response.status_code}）：{item} -> {response.text}")

        for item in DEMO_BUDGETS:
            response = client.post(
                f"{BACKEND_URL}/budgets",
                headers=headers,
                json=item,
            )
            if response.status_code == 201:
                budget_count += 1
            elif response.status_code == 409:
                print(f"预算已存在，跳过：{item['month']} {item['category']}")
            else:
                print(f"预算写入失败（{response.status_code}）：{item} -> {response.text}")

    print(f"写入完成：新增账单 {tx_count} 笔，新增预算 {budget_count} 条。")


if __name__ == "__main__":
    print("=== 一键写入演示账单与预算数据 ===")
    account = input("请输入账号：").strip()
    password = input("请输入密码：").strip()
    user_token = login(account, password)
    seed_data(user_token)
