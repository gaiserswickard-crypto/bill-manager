from sqlalchemy import text

from database import engine

connection = engine.connect()
result = connection.execute(text("SELECT 1"))
value = result.scalar_one()
connection.close()

assert value == 1
print("MySQL 连接成功：SELECT 1 返回 1")
