@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title 考研词表 · 一键部署到云开发

echo.
echo  ==============================================
echo    考研词表 · 一键构建 + 部署到腾讯云开发
echo  ==============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo  [错误] 找不到 python，请先安装 Python 并加入 PATH。
  echo.
  pause
  exit /b 1
)

python deploy.py --deploy
if errorlevel 1 (
  echo.
  echo  [错误] 部署失败，请检查上方输出。
)
echo.
pause
