from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from routers.agent import router as agent_router
from routers.auth import router as auth_router
from routers.budgets import router as budgets_router
from routers.transactions import router as transactions_router

app = FastAPI(title="个人账单管理工作台")
app.include_router(agent_router)
app.include_router(auth_router)
app.include_router(budgets_router)
app.include_router(transactions_router)


@app.get("/", include_in_schema=False)
def serve_web_ui():
    return FileResponse(Path(__file__).resolve().parent / "static" / "index.html")


@app.get("/health")
def health_check():
    return {"status": "ok"}
