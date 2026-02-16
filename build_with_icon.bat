@echo off
echo ==========================================
echo   Smart Downloader Pro - 打包工具 (带图标)
echo ==========================================
echo.

echo [1/4] 检查 Python...
python --version
if errorlevel 1 (
    echo ❌ 未找到 Python
    pause
    exit /b 1
)
echo ✅ Python OK
echo.

echo [2/4] 检查 PyInstaller...
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo 正在安装 PyInstaller...
    python -m pip install pyinstaller
)
echo ✅ PyInstaller OK
echo.

echo [3/4] 检查图标文件...
if exist "rocket.ico" (
    echo ✅ 找到图标: rocket.ico
    set ICON_OPTION=--icon=rocket.ico
) else (
    echo ⚠️  未找到 rocket.ico，将使用默认图标
    echo 提示: 将您的图标命名为 rocket.ico 放在同一目录
    set ICON_OPTION=
)
echo.

echo [4/4] 开始打包...
python -m PyInstaller --clean --onefile --windowed --name "SmartDownloaderPro" %ICON_OPTION% smart_downloader_pro.py
echo.

if exist "dist\SmartDownloaderPro.exe" (
    echo ==========================================
    echo   ✅ 打包成功！
    echo ==========================================
    echo.
    echo 📦 文件位置: dist\SmartDownloaderPro.exe
    echo.
    explorer dist
) else (
    echo ❌ 打包失败，请检查错误信息
)

pause
