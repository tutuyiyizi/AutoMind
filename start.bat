@echo off
chcp 65001 >nul
title 智驾优选 AutoMind - 一键启动
setlocal

set "AUTOMIND_DIR=%~dp0"
set "PYTHON_EXE=C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe"

echo ============================================================
echo   智驾优选 AutoMind - 基于 RAG 与大语言模型的汽车选购智能体
echo ============================================================
echo.

if not exist "%PYTHON_EXE%" (
    echo [错误] 未找到 Conda 环境解释器: %PYTHON_EXE%
    echo 请先检查 llm-agent 环境路径，或修改 start.bat 中的 PYTHON_EXE。
    pause
    exit /b 1
)

echo [1/4] 检查数据库与知识库初始化状态...
if not exist "%AUTOMIND_DIR%data\database\automind.db" (
    "%PYTHON_EXE%" "%AUTOMIND_DIR%scripts\build_dataset.py"
    "%PYTHON_EXE%" "%AUTOMIND_DIR%scripts\build_knowledge_docs.py"
    "%PYTHON_EXE%" "%AUTOMIND_DIR%scripts\init_knowledge_base.py"
)

echo [2/4] 启动 FastAPI 后端服务 (http://127.0.0.1:8000)...
start "AutoMind Backend (8000)" cmd /k "cd /d "%AUTOMIND_DIR%" && set PYTHONPATH=%AUTOMIND_DIR% && "%PYTHON_EXE%" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"

timeout /t 3 /nobreak >nul

echo [3/4] 启动 Vue 3 前端开发服务 (http://127.0.0.1:5173)...
start "AutoMind Frontend (5173)" cmd /k "cd /d "%AUTOMIND_DIR%frontend" && npm run dev"

timeout /t 4 /nobreak >nul

echo [4/4] 打开浏览器访问智驾优选 AutoMind...
start "" "http://127.0.0.1:5173"
start "" "http://127.0.0.1:8000/docs"

echo.
echo 服务已启动：
echo   前端界面：http://127.0.0.1:5173
echo   后端文档：http://127.0.0.1:8000/docs
echo   课程兼容：http://127.0.0.1:8000/chat?question=你好
echo.
pause
