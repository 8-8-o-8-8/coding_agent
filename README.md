Git仓库地址: https://github.com/8-8-o-8-8/coding_agent/

运行方式:
1. python -m venv venv
2. source venv/bin/activate (Windows: venv\Scripts\activate)
3. pip install -r requirements.txt
4. 在 .env 中配置 OPENAI_API_KEY 和 BASE_URL
5. python main.py "你的任务描述"

功能:
1. 自主工具调用：Agent通过大模型决策，自动调用 list_files / read_file / write_file / execute_command
2. 安全路径校验：所有文件操作限制在工作目录内，防止越权访问
3. 自动循环终止：当模型不再请求工具时，认为任务完成并退出
