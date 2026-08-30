import os
import json
import subprocess
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
API_KEY = os.getenv("OPENAI_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")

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

client = OpenAI(api_key=API_KEY)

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