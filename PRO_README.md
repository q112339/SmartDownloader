# 🚀 Smart Downloader Pro - 超级智能下载器

---

## 📋 目录
1. [功能特性](#-功能特性)
2. [快速开始](#-快速开始)
3. [使用教程](#-使用教程)
4. [打包成EXE](#-打包成exe)
5. [技术说明](#-技术说明)

---

## ✨ 功能特性

### 1️⃣ 🇨🇳 国内镜像源自动加速
- **GitHub镜像**：ghproxy.com、gh.api.99988866.xyz 等
- **PyPI镜像**：清华、阿里、腾讯、中科大、华为
- **通用镜像**：清华、阿里、腾讯、中科大、网易

### 2️⃣ ⚡ 多种下载策略
- **策略1**：标准浏览器模式
- **策略2**：无缓存模式
- **策略3**：Range请求回退模式
- 自动轮询，兼容各类服务器！

### 3️⃣ 🧪 智能源测试 + 置信度
- **完美(100%)**：确定是文件，有内容
- **良好(75%)**：能访问，可能是文件
- **存档(50%)**：存档站点
- **失败(0%)**：测试失败，但仍可尝试！

### 4️⃣ 📦 增强的下载引擎
- 最多24线程
- 最多100次重试
- 自动断点续传
- 更大的缓冲区（512KB）
- 更真实的浏览器头

---

## 🚀 快速开始

### 方法一：直接运行Python（推荐开发）

1. **安装依赖**
```bash
pip install PyQt5 requests
```

2. **运行程序**
```bash
python smart_downloader_pro.py
```

---

## 📖 使用教程

### 1. 粘贴下载链接
支持以下类型：
- 🔗 直接文件链接（HTTP/HTTPS）
- 🐙 GitHub Releases / RAW
- 🐍 PyPI包链接

### 2. 点击「🔍 智能嗅探源」
- 自动检测URL类型
- 自动添加国内镜像源
- 测试所有源的可用性
- 显示置信度评分

### 3. 选择源并下载
- 双击表格中的源来选择
- 或直接点击「⚡ 开始下载」自动选择最佳源
- 查看实时进度和日志

---

## 📦 打包成EXE

### 准备工作
1. 确保已安装依赖：
```bash
pip install PyQt5 requests pyinstaller
```

2. （可选）准备图标文件 `rocket.ico` 放在同一目录

### 开始打包

#### 方式一：使用批处理（Windows推荐）
双击 `build.bat` 即可自动打包！

#### 方式二：手动命令
```bash
# 单文件模式（推荐，生成一个EXE）
pyinstaller --onefile --windowed --name "SmartDownloaderPro" smart_downloader_pro.py

# 带图标（需要rocket.ico）
pyinstaller --onefile --windowed --icon=rocket.ico --name "SmartDownloaderPro" smart_downloader_pro.py
```

### 打包结果
- 可执行文件位置：`dist/SmartDownloaderPro.exe`
- 可直接发给其他Windows用户使用！

---

## 🔧 技术说明

### 下载策略
| 策略 | 适用场景 |
|------|----------|
| 策略0 | 标准情况，完整浏览器头 |
| 策略1 | 禁用缓存，适合CDN |
| 策略2 | Range优先，适合支持断点的服务器 |

### 源分类
| 分类 | 说明 | 优先级 |
|------|------|--------|
| direct | 原始地址 | 0 |
| mirror | 国内镜像 | 1 |
| archive | 存档站点 | 3 |
| search | 搜索页面 | 10 |

### User-Agent池
包含 Chrome、Firefox、Safari、Edge、Wget、Curl 等，模拟真实客户端。

---

## 📁 文件说明

| 文件 | 说明 |
|------|------|
| `smart_downloader_pro.py` | ⭐ 主程序（Pro增强版） |
| `smart_downloader.py` | 标准版 |
| `build.bat` | Windows打包批处理 |
| `build.spec` | PyInstaller配置 |
| `PRO_README.md` | 本文档 |
| `requirements.txt` | 依赖列表 |

---

## 💡 常见问题

### Q: 为什么有些源显示失败但还能下载？
A: 源测试是保守的！即使显示失败也可以尝试下载，下载引擎会用多种策略尝试！

### Q: 国内镜像会自动启用吗？
A: 是的！检测到 GitHub/PyPI 等会自动添加镜像源，且在设置中可以开关！

### Q: 下载会卡住吗？
A: 不会！所有耗时操作都在后台线程，界面不会卡死！

---

## 🎉 祝您下载愉快！
