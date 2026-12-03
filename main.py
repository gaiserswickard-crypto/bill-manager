from fastapi import FastAPI

from routers.auth import router as auth_router
from routers.budgets import router as budgets_router
from routers.transactions import router as transactions_router

app = FastAPI(title="个人账单管理工作台")
app.include_router(auth_router)
app.include_router(budgets_router)
app.include_router(transactions_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
