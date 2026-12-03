from uuid import uuid4

from fastapi.testclient import TestClient

from main import app


def register_and_get_headers(client: TestClient, account: str) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "account": account,
            "password": "MyPassword123",
        },
    )
    assert response.status_code == 201, response.text
    access_token = response.json()["access_token"]
    return {"Authorization": f"Bearer {access_token}"}


def test_health_check():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_invalid_requests_return_422():
    with TestClient(app) as client:
        headers = register_and_get_headers(client, "txinvaliduser")
        invalid_amount = client.post(
            "/transactions",
            headers=headers,
            json={
                "amount": -1,
                "category": "测试",
                "occurred_on": "2026-11-22",
            },
        )
        invalid_page = client.get(
            "/transactions",
            headers=headers,
            params={"page": 0},
        )
        invalid_date_range = client.get(
            "/transactions",
            headers=headers,
            params={
                "start_date": "2026-11-22",
                "end_date": "2026-11-21",
            },
        )
        invalid_id = client.get(
            "/transactions/not-a-number",
            headers=headers,
        )

    assert invalid_amount.status_code == 422
    assert invalid_page.status_code == 422
    assert invalid_date_range.status_code == 422
    assert invalid_id.status_code == 422


def test_transaction_crud_flow():
    category = f"自动化测试-{uuid4()}"

    with TestClient(app) as client:
        headers = register_and_get_headers(client, "txcruduser")
        create_response = client.post(
            "/transactions",
            headers=headers,
            json={
                "amount": 25.5,
                "category": category,
                "occurred_on": "2026-11-22",
                "note": "自动化测试",
            },
        )
        assert create_response.status_code == 201, create_response.text

        created = create_response.json()
        transaction_id = created["id"]

        detail_response = client.get(
            f"/transactions/{transaction_id}",
            headers=headers,
        )
        assert detail_response.status_code == 200
        assert detail_response.json() == created

        update_response = client.put(
            f"/transactions/{transaction_id}",
            headers=headers,
            json={
                "amount": 30,
                "category": category,
                "occurred_on": "2026-11-22",
                "note": "已修改",
            },
        )
        assert update_response.status_code == 200
        assert update_response.json()["amount"] == "30.00"
        assert update_response.json()["note"] == "已修改"

        list_response = client.get(
            "/transactions",
            headers=headers,
            params={
                "category": category,
                "start_date": "2026-11-22",
                "end_date": "2026-11-22",
                "page": 1,
                "page_size": 1,
            },
        )
        assert list_response.status_code == 200
        listed = list_response.json()
        assert listed["total"] == 1
        assert listed["items"][0]["id"] == transaction_id

        delete_response = client.delete(
            f"/transactions/{transaction_id}",
            headers=headers,
        )
        assert delete_response.status_code == 204
        assert delete_response.content == b""

        deleted_detail_response = client.get(
            f"/transactions/{transaction_id}",
            headers=headers,
        )
        assert deleted_detail_response.status_code == 404


def test_category_stats():
    category_a = f"统计A-{uuid4()}"
    category_b = f"统计B-{uuid4()}"
    payloads = [
        {
            "amount": 10.25,
            "category": category_a,
            "occurred_on": "2026-11-20",
            "note": "分类统计测试",
        },
        {
            "amount": 4.75,
            "category": category_a,
            "occurred_on": "2026-11-21",
            "note": "分类统计测试",
        },
        {
            "amount": 7,
            "category": category_b,
            "occurred_on": "2026-11-21",
            "note": "分类统计测试",
        },
        {
            "amount": 100,
            "category": category_a,
            "occurred_on": "2026-11-19",
            "note": "日期范围外的测试账单",
        },
    ]

    with TestClient(app) as client:
        headers = register_and_get_headers(client, "txcatstatsuser")
        for payload in payloads:
            response = client.post(
                "/transactions",
                headers=headers,
                json=payload,
            )
            assert response.status_code == 201, response.text

        stats_response = client.get(
            "/transactions/stats/by-category",
            headers=headers,
            params={
                "start_date": "2026-11-20",
                "end_date": "2026-11-21",
            },
        )
        assert stats_response.status_code == 200, stats_response.text

        assert stats_response.json() == {
            "items": [
                {
                    "category": category_a,
                    "total_amount": "15.00",
                    "transaction_count": 2,
                },
                {
                    "category": category_b,
                    "total_amount": "7.00",
                    "transaction_count": 1,
                },
            ]
        }

        invalid_date_response = client.get(
            "/transactions/stats/by-category",
            headers=headers,
            params={
                "start_date": "2026-11-22",
                "end_date": "2026-11-21",
            },
        )
        assert invalid_date_response.status_code == 422


def test_month_stats():
    category_a = f"月度统计A-{uuid4()}"
    category_b = f"月度统计B-{uuid4()}"
    payloads = [
        {
            "amount": 10.25,
            "category": category_a,
            "occurred_on": "2099-10-15",
            "note": "月度统计测试",
        },
        {
            "amount": 4.75,
            "category": category_a,
            "occurred_on": "2099-10-20",
            "note": "月度统计测试",
        },
        {
            "amount": 7,
            "category": category_b,
            "occurred_on": "2099-11-01",
            "note": "月度统计测试",
        },
        {
            "amount": 3.5,
            "category": category_b,
            "occurred_on": "2099-11-30",
            "note": "月度统计测试",
        },
        {
            "amount": 100,
            "category": category_a,
            "occurred_on": "2099-12-15",
            "note": "跨年边界测试",
        },
        {
            "amount": 1000,
            "category": category_a,
            "occurred_on": "2100-01-01",
            "note": "结束月份范围外",
        },
    ]

    with TestClient(app) as client:
        headers = register_and_get_headers(client, "txmonthstatsuser")
        for payload in payloads:
            response = client.post(
                "/transactions",
                headers=headers,
                json=payload,
            )
            assert response.status_code == 201, response.text

        stats_response = client.get(
            "/transactions/stats/by-month",
            headers=headers,
            params={
                "start_month": "2099-10",
                "end_month": "2099-11",
            },
        )
        assert stats_response.status_code == 200, stats_response.text
        assert stats_response.json() == {
            "items": [
                {
                    "month": "2099-10",
                    "total_amount": "15.00",
                    "transaction_count": 2,
                },
                {
                    "month": "2099-11",
                    "total_amount": "10.50",
                    "transaction_count": 2,
                },
            ]
        }

        december_response = client.get(
            "/transactions/stats/by-month",
            headers=headers,
            params={
                "start_month": "2099-12",
                "end_month": "2099-12",
            },
        )
        assert december_response.status_code == 200
        assert december_response.json() == {
            "items": [
                {
                    "month": "2099-12",
                    "total_amount": "100.00",
                    "transaction_count": 1,
                }
            ]
        }

        invalid_format = client.get(
            "/transactions/stats/by-month",
            headers=headers,
            params={"start_month": "2099-1"},
        )
        invalid_month = client.get(
            "/transactions/stats/by-month",
            headers=headers,
            params={"end_month": "2099-13"},
        )
        invalid_range = client.get(
            "/transactions/stats/by-month",
            headers=headers,
            params={
                "start_month": "2099-12",
                "end_month": "2099-11",
            },
        )
        assert invalid_format.status_code == 422
        assert invalid_month.status_code == 422
        assert invalid_range.status_code == 422


def test_transaction_user_isolation():
    with TestClient(app) as client:
        unauth_list = client.get("/transactions")
        assert unauth_list.status_code == 401

        unauth_create = client.post(
            "/transactions",
            json={
                "amount": 10,
                "category": "餐饮",
                "occurred_on": "2026-11-20",
            },
        )
        assert unauth_create.status_code == 401

        headers_a = register_and_get_headers(client, "usera")
        headers_b = register_and_get_headers(client, "userb")

        create_a = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "amount": 50,
                "category": "餐饮",
                "occurred_on": "2026-11-20",
                "note": "A的账单",
            },
        )
        assert create_a.status_code == 201, create_a.text
        a_id = create_a.json()["id"]

        create_b = client.post(
            "/transactions",
            headers=headers_b,
            json={
                "amount": 20,
                "category": "交通",
                "occurred_on": "2026-11-20",
                "note": "B的账单",
            },
        )
        assert create_b.status_code == 201, create_b.text
        b_id = create_b.json()["id"]

        assert (
            client.get(
                f"/transactions/{a_id}",
                headers=headers_b,
            ).status_code
            == 404
        )
        assert (
            client.put(
                f"/transactions/{a_id}",
                headers=headers_b,
                json={
                    "amount": 999,
                    "category": "篡改",
                    "occurred_on": "2026-11-20",
                    "note": "越权修改",
                },
            ).status_code
            == 404
        )
        assert (
            client.delete(
                f"/transactions/{a_id}",
                headers=headers_b,
            ).status_code
            == 404
        )

        get_a = client.get(
            f"/transactions/{a_id}",
            headers=headers_a,
        )
        assert get_a.status_code == 200
        assert get_a.json()["amount"] == "50.00"
        assert get_a.json()["note"] == "A的账单"

        list_b = client.get("/transactions", headers=headers_b)
        assert list_b.status_code == 200
        assert list_b.json()["total"] == 1
        assert [item["id"] for item in list_b.json()["items"]] == [b_id]

        category_stats_b = client.get(
            "/transactions/stats/by-category",
            headers=headers_b,
        )
        assert category_stats_b.status_code == 200
        assert category_stats_b.json() == {
            "items": [
                {
                    "category": "交通",
                    "total_amount": "20.00",
                    "transaction_count": 1,
                }
            ]
        }

        month_stats_b = client.get(
            "/transactions/stats/by-month",
            headers=headers_b,
        )
        assert month_stats_b.status_code == 200
        assert month_stats_b.json() == {
            "items": [
                {
                    "month": "2026-11",
                    "total_amount": "20.00",
                    "transaction_count": 1,
                }
            ]
        }
