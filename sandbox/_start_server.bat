@echo off
cd /d %~dp0..
REM 请从环境变量 DEEPSEEK_API_KEY 读取，或在同级目录 .env 文件中设置
uvicorn backend.api.server:app --host 0.0.0.0 --port 9433
