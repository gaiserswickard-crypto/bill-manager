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


def test_budget_crud_and_conflict():
    category = f"预算CRUD-{uuid4()}"

    with TestClient(app) as client:
        headers = register_and_get_headers(client, "budgetcruduser")
        first_response = client.post(
            "/budgets",
            headers=headers,
            json={
                "month": "2099-01",
                "category": category,
                "amount": 1000,
            },
        )
        assert first_response.status_code == 201, first_response.text
        first_id = first_response.json()["id"]
        assert first_response.json() == {
            "id": first_id,
            "month": "2099-01",
            "category": category,
            "budget_amount": "1000.00",
        }

        second_response = client.post(
            "/budgets",
            headers=headers,
            json={
                "month": "2099-02",
                "category": category,
                "amount": 2000,
            },
        )
        assert second_response.status_code == 201, second_response.text

        duplicate_response = client.post(
            "/budgets",
            headers=headers,
            json={
                "month": "2099-01",
                "category": category,
                "amount": 999,
            },
        )
        assert duplicate_response.status_code == 409

        update_response = client.put(
            f"/budgets/{first_id}",
            headers=headers,
            json={
                "month": "2099-01",
                "category": category,
                "amount": 1200,
            },
        )
        assert update_response.status_code == 200, update_response.text
        assert update_response.json()["budget_amount"] == "1200.00"

        conflict_response = client.put(
            f"/budgets/{first_id}",
            headers=headers,
            json={
                "month": "2099-02",
                "category": category,
                "amount": 1200,
            },
        )
        assert conflict_response.status_code == 409

        unchanged_response = client.get(
            "/budgets",
            headers=headers,
            params={"month": "2099-01"},
        )
        assert unchanged_response.status_code == 200
        assert unchanged_response.json()["items"][0]["budget_amount"] == "1200.00"
        assert unchanged_response.json()["items"][0]["month"] == "2099-01"

        invalid_month_response = client.post(
            "/budgets",
            headers=headers,
            json={
                "month": "2099-13",
                "category": category,
                "amount": 100,
            },
        )
        assert invalid_month_response.status_code == 422

        missing_response = client.put(
            "/budgets/999999999",
            headers=headers,
            json={
                "month": "2099-03",
                "category": category,
                "amount": 100,
            },
        )
        assert missing_response.status_code == 404

        delete_response = client.delete(
            f"/budgets/{first_id}",
            headers=headers,
        )
        assert delete_response.status_code == 204
        assert delete_response.content == b""

        repeated_delete_response = client.delete(
            f"/budgets/{first_id}",
            headers=headers,
        )
        assert repeated_delete_response.status_code == 404


def test_budget_list_usage():
    prefix = f"预算列表-{uuid4()}"
    categories = {
        name: f"{prefix}-{name}"
        for name in ("Under", "Exact", "Over", "Empty")
    }
    budget_ids = []

    with TestClient(app) as client:
        headers = register_and_get_headers(client, "budgetuser")

        for name, amount in [
            ("Under", 1500),
            ("Exact", 1000),
            ("Over", 1000),
            ("Empty", 300),
        ]:
            response = client.post(
                "/budgets",
                headers=headers,
                json={
                    "month": "2099-12",
                    "category": categories[name],
                    "amount": amount,
                },
            )
            assert response.status_code == 201, response.text
            budget_ids.append(response.json()["id"])

        for name, occurred_on, amount in [
            ("Under", "2099-12-15", 500),
            ("Exact", "2099-12-15", 1000),
            ("Over", "2099-12-15", 1200),
            ("Under", "2100-01-01", 1000),
        ]:
            response = client.post(
                "/transactions",
                headers=headers,
                json={
                    "occurred_on": occurred_on,
                    "category": categories[name],
                    "amount": amount,
                },
            )
            assert response.status_code == 201, response.text

        list_response = client.get(
            "/budgets",
            headers=headers,
            params={"month": "2099-12", "page_size": 100},
        )
        assert list_response.status_code == 200, list_response.text
        listed = list_response.json()
        assert listed["total"] == 4

        items = {
            item["category"]: item
            for item in listed["items"]
        }

        under = items[categories["Under"]]
        assert under["spent_amount"] == "500.00"
        assert under["remaining_amount"] == "1000.00"
        assert under["usage_rate"] == "0.3333"
        assert under["is_over_budget"] is False

        exact = items[categories["Exact"]]
        assert exact["spent_amount"] == "1000.00"
        assert exact["remaining_amount"] == "0.00"
        assert exact["usage_rate"] == "1.0000"
        assert exact["is_over_budget"] is False

        over = items[categories["Over"]]
        assert over["spent_amount"] == "1200.00"
        assert over["remaining_amount"] == "-200.00"
        assert over["usage_rate"] == "1.2000"
        assert over["is_over_budget"] is True

        empty = items[categories["Empty"]]
        assert empty["spent_amount"] == "0.00"
        assert empty["remaining_amount"] == "300.00"
        assert empty["usage_rate"] == "0.0000"
        assert empty["is_over_budget"] is False

        first_page = client.get(
            "/budgets",
            headers=headers,
            params={
                "month": "2099-12",
                "page": 1,
                "page_size": 2,
            },
        )
        assert first_page.status_code == 200
        assert first_page.json()["total"] == 4
        assert len(first_page.json()["items"]) == 2
        assert [
            item["id"] for item in first_page.json()["items"]
        ] == [budget_ids[3], budget_ids[2]]

        second_page = client.get(
            "/budgets",
            headers=headers,
            params={
                "month": "2099-12",
                "page": 2,
                "page_size": 2,
            },
        )
        assert [
            item["id"] for item in second_page.json()["items"]
        ] == [budget_ids[1], budget_ids[0]]

        invalid_page = client.get(
            "/budgets",
            headers=headers,
            params={"page": 0},
        )
        assert invalid_page.status_code == 422


def test_budget_user_isolation():
    with TestClient(app) as client:
        unauth_list = client.get("/budgets")
        assert unauth_list.status_code == 401

        unauth_create = client.post(
            "/budgets",
            json={
                "month": "2099-05",
                "category": "餐饮",
                "amount": 1000,
            },
        )
        assert unauth_create.status_code == 401

        headers_a = register_and_get_headers(client, "budgeta")
        headers_b = register_and_get_headers(client, "budgetb")

        budget_a = client.post(
            "/budgets",
            headers=headers_a,
            json={
                "month": "2099-05",
                "category": "餐饮",
                "amount": 1000,
            },
        )
        assert budget_a.status_code == 201, budget_a.text
        a_budget_id = budget_a.json()["id"]

        budget_b = client.post(
            "/budgets",
            headers=headers_b,
            json={
                "month": "2099-05",
                "category": "餐饮",
                "amount": 500,
            },
        )
        assert budget_b.status_code == 201, budget_b.text

        tx_a = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "occurred_on": "2099-05-10",
                "category": "餐饮",
                "amount": 800,
            },
        )
        assert tx_a.status_code == 201, tx_a.text

        tx_b = client.post(
            "/transactions",
            headers=headers_b,
            json={
                "occurred_on": "2099-05-10",
                "category": "餐饮",
                "amount": 100,
            },
        )
        assert tx_b.status_code == 201, tx_b.text

        list_b = client.get(
            "/budgets",
            headers=headers_b,
            params={"month": "2099-05"},
        )
        assert list_b.status_code == 200, list_b.text
        listed_b = list_b.json()
        assert listed_b["total"] == 1
        item_b = listed_b["items"][0]
        assert item_b["budget_amount"] == "500.00"
        assert item_b["spent_amount"] == "100.00"
        assert item_b["remaining_amount"] == "400.00"
        assert item_b["is_over_budget"] is False

        assert (
            client.put(
                f"/budgets/{a_budget_id}",
                headers=headers_b,
                json={
                    "month": "2099-05",
                    "category": "餐饮",
                    "amount": 9999,
                },
            ).status_code
            == 404
        )
        assert (
            client.delete(
                f"/budgets/{a_budget_id}",
                headers=headers_b,
            ).status_code
            == 404
        )

        list_a = client.get(
            "/budgets",
            headers=headers_a,
            params={"month": "2099-05"},
        )
        assert list_a.status_code == 200, list_a.text
        item_a = list_a.json()["items"][0]
        assert item_a["budget_amount"] == "1000.00"
        assert item_a["spent_amount"] == "800.00"
