import os
import json
import subprocess
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
import sys

load_dotenv()
API_KEY = os.getenv("OPENAI_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")
BASE_URL = os.getenv("BASE_URL", "https://api.openai.com/v1")

if not API_KEY or not MODEL_NAME:
    raise ValueError("请在.env中正确填写OPENAI_API_KEY和MODEL_NAME")

#确保所有文件操作都被限制在WORKSPACE_DIR内
def safe_join(relative_path):
    full_path = os.path.join(WORKSPACE_DIR, relative_path)
    #解析绝对路径，消除危险跳转
    abs_path = os.path.abspath(full_path)
    if not abs_path.startswith(os.path.abspath(WORKSPACE_DIR)):
        raise PermissionError(f"禁止访问工作目录外的文件: {relative_path}")
    #确保目录存在（如果是写文件）
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    return abs_path

WORKSPACE_DIR = os.getcwd()

BASE_URL = os.getenv("BASE_URL", "https://api.openai.com/v1")

client = OpenAI(
    api_key=API_KEY,
    base_url=BASE_URL
)

#定义工具
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "列出工作目录下的所有文件和文件夹",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取指定文件的内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "文件相对路径，如 src/main.py"}
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "将内容写入指定文件（覆盖原文件）",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "文件相对路径"},
                    "content": {"type": "string", "description": "要写入的内容"}
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "execute_command",
            "description": "执行系统命令  ",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "要执行的 shell 命令"}
                },
                "required": ["command"]
            }
        }
    }
]

#执行工具函数
def execute_tool(tool_name, params):
    if tool_name == "list_files":
        try:
            files = os.listdir(WORKSPACE_DIR)
            return "\n".join(files)
        except Exception as e:
            return f"列出文件失败: {str(e)}"

    elif tool_name == "read_file":
        try:
            path = safe_join(params["path"])
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            return f"读取文件失败: {str(e)}"

    elif tool_name == "write_file":
        try:
            path = safe_join(params["path"])
            with open(path, "w", encoding="utf-8") as f:
                f.write(params["content"])
            return f"成功写入文件: {params['path']}"
        except Exception as e:
            return f"写入文件失败: {str(e)}"

    elif tool_name == "execute_command":
        try:
            result = subprocess.run(
                params["command"],
                shell=True,
                cwd=WORKSPACE_DIR,
                capture_output=True,
                text=True,
                timeout=30  # 防止死循环
            )
            output = result.stdout + result.stderr
            return output if output.strip() else "(命令执行成功，无输出)"
        except subprocess.TimeoutExpired:
            return "命令执行超时（>30秒）"
        except Exception as e:
            return f"执行命令失败: {str(e)}"

    else:
        return f"未知工具: {tool_name}"

def agent_loop(user_task, max_iterations=15):
    messages = [
        {"role": "system",
         "content": "你是一个编程助手。通过调用工具来完成用户交给你的编程任务。注意：每次只能调用一个工具，拿到结果后再决定下一步。"},
        {"role": "user", "content": user_task}
    ]
    print(f"\n开始执行任务:{user_task}\n")
    for i in range(max_iterations):
        print(f"\n第{i+1}次迭代...")
        # 调用模型
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto"  # 让模型自己决定是否调工具
        )
        assistant_msg = response.choices[0].message
        messages.append(assistant_msg.model_dump())  # 加入历史

        # 情况1：模型没有要求调用工具,认为任务完成
        if not assistant_msg.tool_calls:
            print("\n任务完成！最终回答:")
            print(assistant_msg.content)
            return

        # 情况2：模型要求调用工具
        for tool_call in assistant_msg.tool_calls:
            tool_name = tool_call.function.name
            try:
                params = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                params = {}
            print(f"调用工具: {tool_name}({params})")
            # 执行工具
            result = execute_tool(tool_name, params)
            print(f"工具返回:\n{result[:200]}{'...' if len(result)>200 else ''}")
            # 将工具执行结果塞回对话历史
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": str(result)
            })
    print(f"\n达到最大迭代次数 {max_iterations}，任务可能未完成。")


# ---------- 5. 启动入口 ----------
if __name__ == "__main__":
    # 支持命令行传参，也支持直接输入
    if len(sys.argv) > 1:
        task = " ".join(sys.argv[1:])
    else:
        task = input("请输入你的编程任务: ")

    agent_loop(task)