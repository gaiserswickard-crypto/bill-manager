import os

from dotenv import load_dotenv
from openai import DefaultHttpxClient, OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.environ["LLM_BASE_URL"],
    http_client=DefaultHttpxClient(trust_env=False),
)
model = os.environ["LLM_MODEL"]

tools = [
    {
        "type": "function",
        "function": {
            "name": "add_numbers",
            "description": "计算两个整数之和",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "integer", "description": "第一个整数"},
                    "b": {"type": "integer", "description": "第二个整数"},
                },
                "required": ["a", "b"],
            },
        },
    }
]

response = client.chat.completions.create(
    model=model,
    messages=[
        {"role": "user", "content": "请调用 add_numbers 工具计算 12 加 30"},
    ],
    tools=tools,
)

message = response.choices[0].message
print("模型连通成功：", model)
if message.tool_calls:
    tool_call = message.tool_calls[0]
    print("工具调用支持正常：", tool_call.function.name, tool_call.function.arguments)
else:
    print("文本回复：", message.content)
