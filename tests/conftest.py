import os

# 必须在导入 main 或 database 之前设置，确保测试不会连接开发数据库。
os.environ["DB_NAME"] = "bill_manager_test"
os.environ["JWT_SECRET_KEY"] = "test-only-jwt-secret-key-32-bytes-long"

import pytest
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError

import models  # 导入模型，将数据表注册到 Base
from database import Base, SessionLocal, engine
from models import Budget, Transaction, User


if engine.url.database != "bill_manager_test":
    raise RuntimeError("测试必须连接 bill_manager_test，已停止测试运行")

Base.metadata.create_all(bind=engine)


def clean_test_tables():
    with SessionLocal() as session:
        try:
            session.execute(delete(Transaction))
            session.execute(delete(Budget))
            session.execute(delete(User))
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise


@pytest.fixture(autouse=True)
def clean_test_data():
    clean_test_tables()
    yield
    clean_test_tables()
