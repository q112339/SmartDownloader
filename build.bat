@echo off
echo ==========================================
echo   Smart Downloader Pro - 打包工具
echo ==========================================
echo.

echo [1/4] 检查 Python 和 pip...
python --version
if errorlevel 1 (
    echo ❌ 未找到 Python，请先安装 Python
    pause
    exit /b 1
)
echo ✅ Python 检查通过
echo.

echo [2/4] 安装/更新打包依赖...
pip install pyinstaller
echo.

echo [3/4] 开始打包 (单文件模式)...
pyinstaller --onefile --windowed --name "SmartDownloaderPro" --clean smart_downloader_pro.py
echo.

if exist "dist\SmartDownloaderPro.exe" (
    echo ==========================================
    echo   ✅ 打包成功！
    echo ==========================================
    echo.
    echo 📦 可执行文件位置: dist\SmartDownloaderPro.exe
    echo.
    echo 提示: 如需添加图标，将 rocket.ico 放在同一目录后重新打包
    echo.
) else (
    echo ❌ 打包失败，请检查错误信息
)

pause
