import models  # 执行模型定义，将数据表注册到 Base
from database import Base, engine

Base.metadata.create_all(bind=engine)
print("数据表创建完成：users、transactions、budgets")
