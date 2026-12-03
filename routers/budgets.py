from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from database import SessionLocal
from dependencies import get_current_user
from models import Budget, Transaction, User
from schemas import (
    BudgetInput,
    BudgetListItemResponse,
    BudgetListResponse,
    BudgetResponse,
)

router = APIRouter(prefix="/budgets")


def parse_month(month: str) -> date:
    try:
        return date.fromisoformat(f"{month}-01")
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="month 格式应为 YYYY-MM，且必须是有效月份",
        )


def to_budget_response(budget: Budget) -> BudgetResponse:
    return BudgetResponse(
        id=budget.id,
        month=budget.month.strftime("%Y-%m"),
        category=budget.category,
        budget_amount=budget.amount,
    )


def to_budget_list_item_response(
    budget: Budget,
    spent_amount: Decimal,
) -> BudgetListItemResponse:
    remaining_amount = budget.amount - spent_amount
    usage_rate = (spent_amount / budget.amount).quantize(
        Decimal("0.0001")
    )
    is_over_budget = spent_amount > budget.amount

    return BudgetListItemResponse(
        id=budget.id,
        month=budget.month.strftime("%Y-%m"),
        category=budget.category,
        budget_amount=budget.amount,
        spent_amount=spent_amount,
        remaining_amount=remaining_amount,
        usage_rate=usage_rate,
        is_over_budget=is_over_budget,
    )


def get_spent_amounts(session, user_id: int, month: str | None):
    month_expression = func.date_format(
        Transaction.occurred_on,
        "%Y-%m",
    ).label("month")

    spent_statement = select(
        month_expression,
        Transaction.category,
        func.sum(Transaction.amount).label("spent_amount"),
    ).where(Transaction.user_id == user_id)

    if month is not None:
        spent_statement = spent_statement.where(
            month_expression == month
        )

    spent_statement = spent_statement.group_by(
        month_expression,
        Transaction.category,
    )

    rows = session.execute(spent_statement).all()

    spent_amounts = {}
    for row in rows:
        key = (row.month, row.category)
        spent_amounts[key] = row.spent_amount

    return spent_amounts


@router.post(
    "",
    status_code=201,
    response_model=BudgetResponse,
)
def create_budget(
    budget_data: BudgetInput,
    current_user: User = Depends(get_current_user),
):
    new_budget = Budget(
        user_id=current_user.id,
        month=parse_month(budget_data.month),
        category=budget_data.category,
        amount=budget_data.amount,
    )

    with SessionLocal() as session:
        try:
            session.add(new_budget)
            session.commit()
            session.refresh(new_budget)
        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="该月份和分类的预算已存在",
            )
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="预算保存失败，请稍后重试",
            )

    return to_budget_response(new_budget)


@router.put(
    "/{budget_id}",
    response_model=BudgetResponse,
)
def update_budget(
    budget_id: int,
    budget_data: BudgetInput,
    current_user: User = Depends(get_current_user),
):
    parsed_month = parse_month(budget_data.month)

    with SessionLocal() as session:
        try:
            budget = session.get(Budget, budget_id)
            if budget is None or budget.user_id != current_user.id:
                raise HTTPException(
                    status_code=404,
                    detail="预算不存在",
                )

            budget.month = parsed_month
            budget.category = budget_data.category
            budget.amount = budget_data.amount

            session.commit()
            session.refresh(budget)
        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="该月份和分类的预算已存在",
            )
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="预算更新失败，请稍后重试",
            )

    return to_budget_response(budget)


@router.delete("/{budget_id}", status_code=204)
def delete_budget(
    budget_id: int,
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        try:
            budget = session.get(Budget, budget_id)
            if budget is None or budget.user_id != current_user.id:
                raise HTTPException(
                    status_code=404,
                    detail="预算不存在",
                )

            session.delete(budget)
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="预算删除失败，请稍后重试",
            )


@router.get("", response_model=BudgetListResponse)
def list_budgets(
    month: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
):
    statement = select(Budget).where(
        Budget.user_id == current_user.id
    )
    count_statement = select(func.count(Budget.id)).where(
        Budget.user_id == current_user.id
    )

    if month is not None:
        parsed_month = parse_month(month)
        condition = Budget.month == parsed_month
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    statement = statement.order_by(
        Budget.month.desc(),
        Budget.id.desc(),
    )

    offset = (page - 1) * page_size
    statement = statement.offset(offset).limit(page_size)

    with SessionLocal() as session:
        total = session.scalar(count_statement)
        budgets = session.scalars(statement).all()
        spent_amounts = get_spent_amounts(
            session,
            current_user.id,
            month,
        )

    items = []
    for budget in budgets:
        key = (budget.month.strftime("%Y-%m"), budget.category)
        spent_amount = spent_amounts.get(key, Decimal("0.00"))
        items.append(
            to_budget_list_item_response(
                budget,
                spent_amount,
            )
        )

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
