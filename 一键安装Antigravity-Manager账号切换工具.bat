@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
echo ============================================================
echo   一键安装 Antigravity Manager 账号切换工具 (CC BY-NC-SA 4.0)
echo   默认拉取纯净零反代切号版 · 与 agy-chinese 汉化完全兼容
echo ============================================================
echo.

set "PY_SCRIPT=%~dp0scripts\install_antigravity_manager.py"
set "EXIT_CODE=1"

where python >nul 2>nul
if !errorlevel! equ 0 (
    python "%PY_SCRIPT%" %*
    set "EXIT_CODE=!errorlevel!"
    goto :done
)

where py >nul 2>nul
if !errorlevel! equ 0 (
    py -3 "%PY_SCRIPT%" %*
    set "EXIT_CODE=!errorlevel!"
    goto :done
)

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%PY_SCRIPT%" %*
    set "EXIT_CODE=!errorlevel!"
    goto :done
)

if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" "%PY_SCRIPT%" %*
    set "EXIT_CODE=!errorlevel!"
    goto :done
)

echo [错误] 未找到 Python 3 环境，请先安装 Python 3.8+ 并勾选 Add to PATH。

:done
echo.
if "!EXIT_CODE!"=="0" (
    echo 窗口将在 10 秒后自动关闭（按任意键立即关闭）...
    timeout /t 10 >nul
) else (
    echo [提示] 安装发生错误（退出码: !EXIT_CODE!），请查看上方报错信息。
    pause
)
