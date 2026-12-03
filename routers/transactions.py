from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from database import SessionLocal
from dependencies import get_current_user
from models import Transaction, User
from schemas import (
    CategoryStatsListResponse,
    CategoryStatsResponse,
    MonthStatsListResponse,
    MonthStatsResponse,
    TransactionInput,
    TransactionListResponse,
    TransactionResponse,
)

router = APIRouter(prefix="/transactions")


def parse_month(month: str, param_name: str) -> date:
    try:
        return date.fromisoformat(f"{month}-01")
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"{param_name} 格式应为 YYYY-MM，且必须是有效月份",
        )


@router.post(
    "",
    status_code=201,
    response_model=TransactionResponse,
)
def create_transaction(
    transaction_data: TransactionInput,
    current_user: User = Depends(get_current_user),
):
    new_transaction = Transaction(
        user_id=current_user.id,
        amount=transaction_data.amount,
        category=transaction_data.category,
        occurred_on=transaction_data.occurred_on,
        note=transaction_data.note,
    )

    with SessionLocal() as session:
        try:
            session.add(new_transaction)
            session.commit()
            session.refresh(new_transaction)
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="账单保存失败，请稍后重试",
            )

    return new_transaction


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
)
def get_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        transaction = session.get(Transaction, transaction_id)

    if transaction is None or transaction.user_id != current_user.id:
        raise HTTPException(
            status_code=404,
            detail="账单不存在",
        )

    return transaction


@router.put(
    "/{transaction_id}",
    response_model=TransactionResponse,
)
def update_transaction(
    transaction_id: int,
    transaction_data: TransactionInput,
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        try:
            transaction = session.get(Transaction, transaction_id)
            if transaction is None or transaction.user_id != current_user.id:
                raise HTTPException(
                    status_code=404,
                    detail="账单不存在",
                )

            transaction.amount = transaction_data.amount
            transaction.category = transaction_data.category
            transaction.occurred_on = transaction_data.occurred_on
            transaction.note = transaction_data.note

            session.commit()
            session.refresh(transaction)
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="账单更新失败，请稍后重试",
            )

    return transaction


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        try:
            transaction = session.get(Transaction, transaction_id)
            if transaction is None or transaction.user_id != current_user.id:
                raise HTTPException(
                    status_code=404,
                    detail="账单不存在",
                )

            session.delete(transaction)
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="账单删除失败，请稍后重试",
            )


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
):
    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise HTTPException(
            status_code=422,
            detail="start_date 不能晚于 end_date",
        )

    statement = select(Transaction).where(
        Transaction.user_id == current_user.id
    )
    count_statement = select(func.count(Transaction.id)).where(
        Transaction.user_id == current_user.id
    )

    if category is not None:
        condition = Transaction.category == category.strip()
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    if start_date is not None:
        condition = Transaction.occurred_on >= start_date
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    if end_date is not None:
        condition = Transaction.occurred_on <= end_date
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    statement = statement.order_by(
        Transaction.occurred_on.desc(),
        Transaction.id.desc(),
    )

    offset = (page - 1) * page_size
    statement = statement.offset(offset).limit(page_size)

    with SessionLocal() as session:
        total = session.scalar(count_statement)
        transactions = session.scalars(statement).all()

    return {
        "items": transactions,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get(
    "/stats/by-category",
    response_model=CategoryStatsListResponse,
)
def get_category_stats(
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(get_current_user),
):
    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise HTTPException(
            status_code=422,
            detail="start_date 不能晚于 end_date",
        )

    statement = select(
        Transaction.category,
        func.sum(Transaction.amount).label("total_amount"),
        func.count(Transaction.id).label("transaction_count"),
    ).where(Transaction.user_id == current_user.id)

    if start_date is not None:
        statement = statement.where(
            Transaction.occurred_on >= start_date
        )

    if end_date is not None:
        statement = statement.where(
            Transaction.occurred_on <= end_date
        )

    statement = statement.group_by(
        Transaction.category
    ).order_by(Transaction.category)

    with SessionLocal() as session:
        rows = session.execute(statement).all()

    items = []
    for row in rows:
        item = CategoryStatsResponse(
            category=row.category,
            total_amount=row.total_amount,
            transaction_count=row.transaction_count,
        )
        items.append(item)

    return {"items": items}


@router.get(
    "/stats/by-month",
    response_model=MonthStatsListResponse,
)
def get_month_stats(
    start_month: str | None = None,
    end_month: str | None = None,
    current_user: User = Depends(get_current_user),
):
    parsed_start_month = None
    if start_month is not None:
        parsed_start_month = parse_month(start_month, "start_month")

    parsed_end_month = None
    if end_month is not None:
        parsed_end_month = parse_month(end_month, "end_month")

    if (
        parsed_start_month is not None
        and parsed_end_month is not None
        and parsed_start_month > parsed_end_month
    ):
        raise HTTPException(
            status_code=422,
            detail="start_month 不能晚于 end_month",
        )

    end_exclusive = None
    if parsed_end_month is not None:
        if parsed_end_month.month == 12:
            end_exclusive = date(
                parsed_end_month.year + 1,
                1,
                1,
            )
        else:
            end_exclusive = date(
                parsed_end_month.year,
                parsed_end_month.month + 1,
                1,
            )

    month_expression = func.date_format(
        Transaction.occurred_on,
        "%Y-%m",
    ).label("month")

    statement = select(
        month_expression,
        func.sum(Transaction.amount).label("total_amount"),
        func.count(Transaction.id).label("transaction_count"),
    ).where(Transaction.user_id == current_user.id)

    if parsed_start_month is not None:
        statement = statement.where(
            Transaction.occurred_on >= parsed_start_month
        )

    if end_exclusive is not None:
        statement = statement.where(
            Transaction.occurred_on < end_exclusive
        )

    statement = statement.group_by(
        month_expression
    ).order_by(month_expression)

    with SessionLocal() as session:
        rows = session.execute(statement).all()

    items = []
    for row in rows:
        item = MonthStatsResponse(
            month=row.month,
            total_amount=row.total_amount,
            transaction_count=row.transaction_count,
        )
        items.append(item)

    return {"items": items}
