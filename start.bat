@echo off
chcp 65001 >nul
echo ========================================
echo 图像生成工作流 - 启动器
echo ========================================
echo.
echo 选择启动模式:
echo   1. Web UI (推荐)
echo   2. 命令行 - 交互式
echo   3. 命令行 - 批量示例
echo   4. 退出
echo.
set /p choice="请输入选项 (1-4): "

if "%choice%"=="1" goto webui
if "%choice%"=="2" goto interactive
if "%choice%"=="3" goto batch
if "%choice%"=="4" goto end

:webui
echo.
echo 启动 Web UI...
python webui.py
goto end

:interactive
echo.
echo 启动交互式模式...
python workflow.py
goto end

:batch
echo.
echo 运行批量示例...
python workflow.py --batch examples\batch-config.json
goto end

:end
pause
