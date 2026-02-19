import certifi
import ssl

import httpx
from openai import OpenAI

# 创建自定义SSL上下文
ssl_context = ssl.create_default_context(cafile=certifi.where())

client = OpenAI(
    api_key="sk-93fa7daf843b4e10b59249e08c2dc359",
    base_url="https://api.deepseek.com",
    http_client=httpx.Client(verify=ssl_context)  # 使用自定义SSL上下文
)

# 发送请求
response = client.chat.completions.create(
    model="deepseek-chat",  # 或 "deepseek-coder"
    messages=[
        {"role": "user", "content": "你好"}
    ],
    stream=False
)

# 打印回复
print(response.choices[0].message.content)