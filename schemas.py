from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class UserRegisterInput(BaseModel):
    account: str
    password: str = Field(
        min_length=8,
        max_length=15,
        pattern="^[A-Za-z0-9]+$",
    )


class UserLoginInput(BaseModel):
    account: str
    password: str = Field(
        min_length=8,
        max_length=15,
        pattern="^[A-Za-z0-9]+$",
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CurrentUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account: str
    display_name: str | None


class DisplayNameUpdateInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    display_name: str = Field(min_length=1, max_length=50)


class TransactionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    category: str = Field(min_length=1, max_length=50)
    occurred_on: date
    note: str = Field(default="", max_length=200)


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: Decimal
    category: str
    occurred_on: date
    note: str


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int


class CategoryStatsResponse(BaseModel):
    category: str
    total_amount: Decimal
    transaction_count: int


class CategoryStatsListResponse(BaseModel):
    items: list[CategoryStatsResponse]


class MonthStatsResponse(BaseModel):
    month: str
    total_amount: Decimal
    transaction_count: int


class MonthStatsListResponse(BaseModel):
    items: list[MonthStatsResponse]


class BudgetInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    month: str
    category: str = Field(min_length=1, max_length=50)
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class BudgetResponse(BaseModel):
    id: int
    month: str
    category: str
    budget_amount: Decimal


class BudgetListItemResponse(BaseModel):
    id: int
    month: str
    category: str
    budget_amount: Decimal
    spent_amount: Decimal
    remaining_amount: Decimal
    usage_rate: Decimal
    is_over_budget: bool


class BudgetListResponse(BaseModel):
    items: list[BudgetListItemResponse]
    total: int
    page: int
    page_size: int


class AgentChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class AgentChatResponse(BaseModel):
    reply: str
