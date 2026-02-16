import os
import sys
import time
import json
import re
import random
import threading
import uuid
import base64
import zlib
import hashlib
from datetime import datetime
from urllib.parse import urlparse, quote, urljoin, unquote
from collections import defaultdict

import requests
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLineEdit, QLabel, QProgressBar, QTableWidget, 
                             QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QTabWidget,
                             QSpinBox, QCheckBox, QGroupBox, QFormLayout, QSplitter, QTextEdit,
                             QComboBox, QScrollArea, QFrame, QTextBrowser, QDialog, QDialogButtonBox,
                             QListWidget, QListWidgetItem)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread
from PyQt5.QtGui import QFont, QColor, QTextCursor, QIcon


class EnhancedSourceSniffer:
    def __init__(self):
        self.domestic_mirrors = {
            'github': [
                ('GitHub 镜像 (ghproxy.com)', 'https://ghproxy.com/'),
                ('GitHub 镜像 (gh.api.99988866.xyz)', 'https://gh.api.99988866.xyz/'),
                ('GitHub 镜像 (mirror.ghproxy.com)', 'https://mirror.ghproxy.com/'),
                ('GitHub 镜像 (ghproxy.net)', 'https://ghproxy.net/'),
                ('GitHub 镜像 (gh.1888866.xyz)', 'https://gh.1888866.xyz/'),
            ],
            'pypi': [
                ('清华 PyPI', 'https://pypi.tuna.tsinghua.edu.cn/simple/'),
                ('阿里 PyPI', 'https://mirrors.aliyun.com/pypi/simple/'),
                ('腾讯 PyPI', 'https://mirrors.cloud.tencent.com/pypi/simple/'),
                ('中科大 PyPI', 'https://pypi.mirrors.ustc.edu.cn/simple/'),
                ('华为 PyPI', 'https://mirrors.huaweicloud.com/repository/pypi/simple/'),
            ],
            'general': [
                ('中科大镜像', 'https://mirrors.ustc.edu.cn/'),
                ('清华镜像', 'https://mirrors.tuna.tsinghua.edu.cn/'),
                ('阿里镜像', 'https://mirrors.aliyun.com/'),
                ('腾讯镜像', 'https://mirrors.cloud.tencent.com/'),
                ('华为镜像', 'https://mirrors.huaweicloud.com/'),
                ('网易镜像', 'https://mirrors.163.com/'),
            ]
        }
        
        self.archive_sites = [
            ('Wayback Machine', 'https://web.archive.org/web/'),
            ('Archive.is', 'https://archive.is/'),
        ]
        
        self.search_engines = [
            ('Bing', 'https://www.bing.com/search?q='),
            ('百度', 'https://www.baidu.com/s?wd='),
            ('DuckDuckGo', 'https://duckduckgo.com/?q='),
        ]
    
    def sniff_sources(self, url):
        sources = []
        parsed = urlparse(url)
        domain = parsed.netloc
        path = parsed.path
        
        sources.append({
            'name': '原始地址 (HTTPS)',
            'url': url if parsed.scheme == 'https' else url.replace('http://', 'https://'),
            'type': 'original_https',
            'priority': 0,
            'category': 'direct'
        })
        
        sources.append({
            'name': '原始地址 (HTTP)',
            'url': url if parsed.scheme == 'http' else url.replace('https://', 'http://'),
            'type': 'original_http',
            'priority': 0,
            'category': 'direct'
        })
        
        if 'github.com' in domain:
            for name, prefix in self.domestic_mirrors['github']:
                sources.append({
                    'name': name,
                    'url': prefix + url,
                    'type': 'github_mirror',
                    'priority': 1,
                    'category': 'mirror'
                })
        
        if 'pypi.org' in domain:
            for name, prefix in self.domestic_mirrors['pypi']:
                sources.append({
                    'name': name,
                    'url': prefix + os.path.basename(path),
                    'type': 'pypi_mirror',
                    'priority': 1,
                    'category': 'mirror'
                })
        
        for name, prefix in self.archive_sites:
            sources.append({
                'name': name,
                'url': prefix + '*' + url,
                'type': 'archive',
                'priority': 3,
                'category': 'archive'
            })
        
        filename = os.path.basename(path)
        if filename and len(filename) > 3:
            for name, prefix in self.search_engines:
                sources.append({
                    'name': f'{name}搜索: {filename[:25]}',
                    'url': prefix + quote(filename),
                    'type': 'search',
                    'priority': 10,
                    'category': 'search'
                })
        
        return sources


class RobustDownloadEngine:
    def __init__(self):
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
            'Wget/1.21.2',
            'curl/8.4.0',
        ]
        
        self.download_strategies = [
            self._strategy_direct,
            self._strategy_no_head,
            self._strategy_range_fallback,
        ]
    
    def get_headers(self, strategy=0):
        headers = {
            'User-Agent': random.choice(self.user_agents),
        }
        
        if strategy == 0:
            headers.update({
                'Accept': '*/*',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            })
        elif strategy == 1:
            headers.update({
                'Accept': '*/*',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            })
        
        return headers
    
    def _strategy_direct(self, url, proxies, timeout):
        return requests.get(url, headers=self.get_headers(0), proxies=proxies,
                           stream=True, allow_redirects=True, timeout=timeout)
    
    def _strategy_no_head(self, url, proxies, timeout):
        return requests.get(url, headers=self.get_headers(1), proxies=proxies,
                           stream=True, allow_redirects=True, timeout=timeout)
    
    def _strategy_range_fallback(self, url, proxies, timeout):
        headers = self.get_headers(0)
        headers['Range'] = 'bytes=0-'
        return requests.get(url, headers=headers, proxies=proxies,
                           stream=True, allow_redirects=True, timeout=timeout)


class SourceTester(QThread):
    tested = pyqtSignal(dict)
    finished = pyqtSignal(list)
    log = pyqtSignal(str)
    
    def __init__(self, sources, proxies=None):
        super().__init__()
        self.sources = sources
        self.proxies = proxies
        self.results = []
        self.engine = RobustDownloadEngine()
    
    def run(self):
        self.log.emit("🧪 开始智能源测试...")
        threads = []
        lock = threading.Lock()
        
        def test_worker(source):
            result = self._test_source(source)
            with lock:
                self.results.append(result)
                self.tested.emit(result)
        
        for source in self.sources:
            if len(threads) >= 4:
                for t in threads:
                    t.join(timeout=10)
                threads = []
            t = threading.Thread(target=test_worker, args=(source,), daemon=True)
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join(timeout=12)
        
        self.log.emit(f"✅ 源测试完成，共测试 {len(self.results)} 个")
        self.finished.emit(self.results)
    
    def _test_source(self, source):
        result = {
            'source': source,
            'available': False,
            'error': None,
            'status_code': None,
            'confidence': 0,
            'is_webpage': False,
        }
        
        url = source['url']
        category = source.get('category', 'unknown')
        
        if category == 'search':
            result['status'] = 'search_page'
            result['is_webpage'] = True
            return result
        
        for strategy_idx in range(2):
            try:
                headers = self.engine.get_headers(strategy_idx)
                response = requests.get(url, headers=headers, proxies=self.proxies,
                                       stream=True, allow_redirects=True, timeout=10)
                
                ctype = response.headers.get('content-type', '').lower()
                is_web = 'text/html' in ctype or 'application/xhtml' in ctype
                
                try:
                    chunk = next(response.iter_content(chunk_size=256), None)
                    has_content = chunk is not None and len(chunk) > 0
                except:
                    has_content = False
                finally:
                    response.close()
                
                result['status_code'] = response.status_code
                result['is_webpage'] = is_web
                
                if response.status_code in [200, 206]:
                    if not is_web and has_content:
                        result['available'] = True
                        result['confidence'] = 100
                        result['status'] = 'perfect'
                    elif not is_web:
                        result['available'] = True
                        result['confidence'] = 75
                        result['status'] = 'good'
                    elif category == 'archive':
                        result['available'] = True
                        result['confidence'] = 50
                        result['status'] = 'maybe_archive'
                    else:
                        result['available'] = False
                        result['status'] = 'webpage'
                else:
                    result['available'] = False
                    result['status'] = 'bad_status'
                
                break
                
            except Exception as e:
                result['error'] = str(e)[:40]
                result['status'] = 'error'
        
        return result


class ProDownloadWorker(QThread):
    progress = pyqtSignal(str, int, int, float)
    status = pyqtSignal(str, str)
    finished = pyqtSignal(str, bool, str)
    log = pyqtSignal(str)
    
    def __init__(self, download_id, url, save_path, num_threads=8, proxies=None, max_retries=30):
        super().__init__()
        self.download_id = download_id
        self.url = url
        self.save_path = save_path
        self.num_threads = num_threads
        self.proxies = proxies
        self.max_retries = max_retries
        self.is_cancelled = False
        self.engine = RobustDownloadEngine()
    
    def run(self):
        self.status.emit(self.download_id, '准备中...')
        self.log.emit(f"📥 开始下载: {self.url[:50]}...")
        
        for attempt in range(self.max_retries):
            if self.is_cancelled:
                self.finished.emit(self.download_id, False, '已取消')
                return
            
            try:
                if attempt > 0:
                    wait = min(2 ** min(attempt, 6) + random.uniform(0, 2), 25)
                    self.status.emit(self.download_id, f'重试 {attempt}/{self.max_retries} ({wait:.1f}s)')
                    self.log.emit(f"🔄 重试 {attempt}/{self.max_retries}，等待 {wait:.1f}s")
                    time.sleep(wait)
                
                strategy_idx = attempt % len(self.engine.download_strategies)
                self.log.emit(f"   使用策略: {strategy_idx + 1}")
                
                result = self._download_with_strategy(strategy_idx)
                if result['success']:
                    self.finished.emit(self.download_id, True, result['path'])
                    return
                
                self.log.emit(f"⚠️ 尝试 {attempt+1} 失败: {result.get('error', '?')[:45]}")
                
            except Exception as e:
                self.log.emit(f"❌ 异常: {str(e)[:50]}")
        
        self.finished.emit(self.download_id, False, '达到最大重试次数')
    
    def _download_with_strategy(self, strategy_idx):
        try:
            headers = self.engine.get_headers(strategy_idx)
            response = requests.get(self.url, headers=headers, proxies=self.proxies,
                                   stream=True, allow_redirects=True, timeout=30)
            
            file_size = int(response.headers.get('content-length', 0))
            accept_ranges = response.headers.get('accept-ranges', 'none').lower() == 'bytes'
            
            filename = self._extract_filename(response.headers, self.url)
            full_path = os.path.join(self.save_path, filename)
            temp_path = full_path + '.sdpro'
            
            downloaded = 0
            if os.path.exists(temp_path):
                downloaded = os.path.getsize(temp_path)
            
            self.status.emit(self.download_id, '下载中...')
            
            if accept_ranges and file_size > 10 * 1024 * 1024 and self.num_threads > 1:
                success = self._download_multithread(temp_path, file_size, downloaded, strategy_idx)
            else:
                success = self._download_single(temp_path, downloaded, strategy_idx)
            
            if success:
                if os.path.exists(full_path):
                    os.remove(full_path)
                os.rename(temp_path, full_path)
                self.log.emit(f"✅ 下载完成: {filename}")
                return {'success': True, 'path': full_path}
            
            return {'success': False, 'error': '未完成'}
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _download_single(self, temp_path, start_pos, strategy_idx):
        try:
            headers = self.engine.get_headers(strategy_idx)
            if start_pos > 0:
                headers['Range'] = f'bytes={start_pos}-'
            
            response = requests.get(self.url, headers=headers, proxies=self.proxies,
                                    stream=True, allow_redirects=True, timeout=60)
            
            file_size = int(response.headers.get('content-length', 0)) + start_pos
            downloaded = start_pos
            last_update = time.time()
            start_time = time.time()
            
            with open(temp_path, 'ab' if start_pos > 0 else 'wb') as f:
                for chunk in response.iter_content(chunk_size=524288):
                    if self.is_cancelled:
                        return False
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        now = time.time()
                        if now - last_update > 0.15:
                            speed = downloaded / (now - start_time) if now > start_time else 0
                            self.progress.emit(self.download_id, downloaded, file_size, speed)
                            last_update = now
            
            return True
        except:
            return False
    
    def _download_multithread(self, temp_path, file_size, already_downloaded, strategy_idx):
        try:
            num_threads = min(self.num_threads, 12)
            chunk_size = file_size // num_threads
            parts = []
            threads = []
            downloaded = already_downloaded
            start_time = time.time()
            lock = threading.Lock()
            
            def dl_chunk(start, end, part_file, tid):
                nonlocal downloaded
                try:
                    current_start = start
                    if os.path.exists(part_file):
                        current_start += os.path.getsize(part_file)
                    
                    if current_start > end:
                        return
                    
                    headers = self.engine.get_headers(strategy_idx)
                    headers['Range'] = f'bytes={current_start}-{end}'
                    
                    resp = requests.get(self.url, headers=headers, proxies=self.proxies,
                                       stream=True, allow_redirects=True, timeout=60)
                    
                    with open(part_file, 'ab' if current_start > start else 'wb') as f:
                        for chunk in resp.iter_content(chunk_size=524288):
                            if self.is_cancelled:
                                return
                            if chunk:
                                f.write(chunk)
                                with lock:
                                    downloaded += len(chunk)
                                speed = downloaded / (time.time() - start_time)
                                self.progress.emit(self.download_id, downloaded, file_size, speed)
                except:
                    pass
            
            for i in range(num_threads):
                start = i * chunk_size
                end = file_size - 1 if i == num_threads - 1 else (i + 1) * chunk_size - 1
                part_file = f"{temp_path}.sdpart{i}"
                parts.append(part_file)
                
                t = threading.Thread(target=dl_chunk, args=(start, end, part_file, i), daemon=True)
                threads.append(t)
                t.start()
            
            for t in threads:
                t.join()
            
            if self.is_cancelled:
                return False
            
            with open(temp_path, 'wb') as outfile:
                for p in parts:
                    if os.path.exists(p):
                        with open(p, 'rb') as infile:
                            outfile.write(infile.read())
                        os.remove(p)
            
            return True
        except:
            return False
    
    def _extract_filename(self, headers, url):
        cd = headers.get('content-disposition', '')
        if 'filename=' in cd:
            m = re.search(r'filename[^;=\n]*=(([\'"]).*?\2|[^;\n]*)', cd)
            if m:
                return os.path.basename(m.group(1).strip('"\''))
        
        parsed = urlparse(url)
        fn = os.path.basename(parsed.path)
        
        if not fn or '.' not in fn:
            h = hashlib.md5(url.encode()).hexdigest()[:10]
            fn = f'smart_download_{h}.file'
        
        return fn
    
    def cancel(self):
        self.is_cancelled = True


class SmartDownloaderPro(QMainWindow):
    def __init__(self):
        super().__init__()
        self.proxies = None
        self.active_downloads = {}
        self.all_sources = []
        self.source_results = []
        self.table_sources = []
        self.selected_source_url = None
        self.selected_source_name = None
        self.sniffer = EnhancedSourceSniffer()
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle('🚀 Smart Downloader Pro - 超级智能下载器')
        self.setGeometry(100, 100, 1600, 1000)
        
        try:
            icon_path = os.path.join(os.path.dirname(__file__), 'rocket.ico')
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
        except:
            pass
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        title = QLabel('🚀 Smart Downloader Pro - 超级智能下载器')
        title.setFont(QFont('Arial', 22, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet('color: #0D47A1;')
        main_layout.addWidget(title)
        
        url_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('请输入下载链接 (HTTP/HTTPS) - 支持 GitHub/PyPI/直接链接...')
        self.url_input.setFont(QFont('Arial', 12))
        url_layout.addWidget(self.url_input)
        
        self.find_sources_btn = QPushButton('🔍 智能嗅探源')
        self.find_sources_btn.clicked.connect(self.start_find_sources)
        self.find_sources_btn.setStyleSheet('background-color: #1565C0; color: white; font-weight: bold; padding: 12px; font-size: 11px;')
        url_layout.addWidget(self.find_sources_btn)
        
        self.browse_btn = QPushButton('📁 保存位置')
        self.browse_btn.clicked.connect(self.browse_path)
        url_layout.addWidget(self.browse_btn)
        
        self.save_path_label = QLabel(os.path.expanduser('~/Downloads'))
        self.save_path_label.setFont(QFont('Arial', 9))
        url_layout.addWidget(self.save_path_label)
        
        self.clear_sel_btn = QPushButton('❌ 清除选择')
        self.clear_sel_btn.clicked.connect(self.clear_selection)
        self.clear_sel_btn.setStyleSheet('background-color: #FFC107; color: black; padding: 12px;')
        url_layout.addWidget(self.clear_sel_btn)
        
        self.download_btn = QPushButton('⚡ 开始下载')
        self.download_btn.clicked.connect(self.start_download)
        self.download_btn.setStyleSheet('background-color: #2E7D32; color: white; font-weight: bold; padding: 12px; font-size: 12px;')
        url_layout.addWidget(self.download_btn)
        
        main_layout.addLayout(url_layout)
        
        settings_layout = QHBoxLayout()
        
        dl_group = QGroupBox('⚙️ 下载设置')
        dl_form = QFormLayout()
        
        self.thread_spin = QSpinBox()
        self.thread_spin.setRange(1, 24)
        self.thread_spin.setValue(10)
        dl_form.addRow('线程数:', self.thread_spin)
        
        self.retry_spin = QSpinBox()
        self.retry_spin.setRange(1, 100)
        self.retry_spin.setValue(30)
        dl_form.addRow('最大重试:', self.retry_spin)
        
        self.use_mirrors = QCheckBox('使用国内镜像')
        self.use_mirrors.setChecked(True)
        dl_form.addRow('', self.use_mirrors)
        
        self.use_archives = QCheckBox('使用存档站点')
        self.use_archives.setChecked(True)
        dl_form.addRow('', self.use_archives)
        
        dl_group.setLayout(dl_form)
        settings_layout.addWidget(dl_group)
        
        proxy_group = QGroupBox('🌐 代理')
        proxy_form = QFormLayout()
        self.proxy_type = QComboBox()
        self.proxy_type.addItems(['无', 'HTTP/HTTPS', 'SOCKS5'])
        proxy_form.addRow('类型:', self.proxy_type)
        
        self.proxy_addr = QLineEdit()
        self.proxy_addr.setPlaceholderText('127.0.0.1:7890')
        proxy_form.addRow('地址:', self.proxy_addr)
        
        self.apply_proxy = QPushButton('应用')
        self.apply_proxy.clicked.connect(self.set_proxy)
        proxy_form.addRow('', self.apply_proxy)
        
        proxy_group.setLayout(proxy_form)
        settings_layout.addWidget(proxy_group)
        
        main_layout.addLayout(settings_layout)
        
        self.info_browser = QTextBrowser()
        self.info_browser.setMaximumHeight(100)
        self.info_browser.setOpenExternalLinks(True)
        self.info_browser.setStyleSheet('background-color: #E3F2FD; color: #0D47A1;')
        info_group = QGroupBox('🧠 智能分析')
        info_layout = QVBoxLayout()
        info_layout.addWidget(self.info_browser)
        info_group.setLayout(info_layout)
        main_layout.addWidget(info_group)
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(130)
        self.log_text.setFont(QFont('Consolas', 9))
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet('background-color: #0d1117; color: #c9d1d9;')
        log_group = QGroupBox('📋 实时日志')
        log_layout = QVBoxLayout()
        log_layout.addWidget(self.log_text)
        log_group.setLayout(log_layout)
        main_layout.addWidget(log_group)
        
        self.tabs = QTabWidget()
        
        self.download_table = QTableWidget()
        self.download_table.setColumnCount(8)
        self.download_table.setHorizontalHeaderLabels(['文件名', '总大小', '已下载', '进度', '速度', '状态', '来源', '操作'])
        self.download_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabs.addTab(self.download_table, '📥 下载任务')
        
        self.sources_table = QTableWidget()
        self.sources_table.setColumnCount(6)
        self.sources_table.setHorizontalHeaderLabels(['名称', '类型', '状态', '置信度', '状态码', 'URL'])
        self.sources_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sources_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.sources_table.cellDoubleClicked.connect(self.on_source_double_clicked)
        self.tabs.addTab(self.sources_table, '🔗 可用源')
        
        self.tabs.addTab(QLabel('📜 历史记录 (开发中)'), '📜 历史')
        
        main_layout.addWidget(self.tabs)
        
        self.log("✅ Smart Downloader Pro 启动完成！")
        self.log("💡 提示：粘贴URL，点击「🔍 智能嗅探源」，然后双击选择源下载！")
        self.info_browser.setText("""
        <h3>🚀 欢迎使用 Smart Downloader Pro!</h3>
        <p><b>特色功能:</b></p>
        <ul>
            <li>🇨🇳 国内镜像源自动加速（清华、阿里、腾讯、中科大等）</li>
            <li>🔍 多种下载策略，兼容各类服务器</li>
            <li>⚡ 多线程 + 断点续传</li>
            <li>🧪 智能源测试 + 置信度评分</li>
        </ul>
        """)
    
    def log(self, msg):
        ts = datetime.now().strftime('%H:%M:%S')
        self.log_text.append(f'[{ts}] {msg}')
        self.log_text.moveCursor(QTextCursor.End)
    
    def browse_path(self):
        path = QFileDialog.getExistingDirectory(self, '选择保存位置', self.save_path_label.text())
        if path:
            self.save_path_label.setText(path)
            self.log(f"📂 保存位置: {path}")
    
    def set_proxy(self):
        ptype = self.proxy_type.currentText()
        if ptype == '无':
            self.proxies = None
            self.log("🔌 代理已禁用")
        else:
            addr = self.proxy_addr.text()
            if addr:
                if '://' not in addr:
                    prefix = 'http://' if ptype == 'HTTP/HTTPS' else 'socks5://'
                    addr = prefix + addr
                self.proxies = {'http': addr, 'https': addr}
                self.log(f"🔌 代理已设置: {addr}")
        QMessageBox.information(self, '提示', '代理设置已应用')
    
    def clear_selection(self):
        self.selected_source_url = None
        self.selected_source_name = None
        self.log("❌ 已清除源选择")
        self.log("  (现在会自动选择最佳源)")
    
    def start_find_sources(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, '警告', '请先输入URL')
            return
        
        self.sources_table.setRowCount(0)
        self.all_sources = []
        self.source_results = []
        self.table_sources = []
        self.selected_source_url = None
        self.selected_source_name = None
        self.find_sources_btn.setEnabled(False)
        self.find_sources_btn.setText('嗅探中...')
        
        self.log("🧠 开始智能嗅探...")
        
        sources = self.sniffer.sniff_sources(url)
        filtered = []
        
        for s in sources:
            cat = s.get('category', '')
            if cat == 'mirror' and not self.use_mirrors.isChecked():
                continue
            if cat == 'archive' and not self.use_archives.isChecked():
                continue
            filtered.append(s)
        
        self.all_sources = filtered
        self.log(f"📋 生成了 {len(filtered)} 个候选源")
        
        html = f"""
        <h3>🧠 智能分析结果</h3>
        <p><b>域名:</b> {urlparse(url).netloc}</p>
        <p><b>文件名:</b> {os.path.basename(urlparse(url).path) or '未知'}</p>
        <p><b>候选源:</b> {len(filtered)} 个</p>
        <p><b>镜像源:</b> {'已启用' if self.use_mirrors.isChecked() else '已禁用'}</p>
        """
        self.info_browser.setText(html)
        
        self.tester = SourceTester(self.all_sources, self.proxies)
        self.tester.log.connect(self.log)
        self.tester.tested.connect(self.on_source_tested)
        self.tester.finished.connect(self.on_sources_finished)
        self.tester.start()
    
    def on_source_tested(self, result):
        row = self.sources_table.rowCount()
        self.sources_table.insertRow(row)
        self.source_results.append(result)
        
        source = result['source']
        self.table_sources.append(source)
        
        test_status = result.get('status', 'unknown')
        confidence = result.get('confidence', 0)
        is_web = result.get('is_webpage', False)
        
        self.sources_table.setItem(row, 0, QTableWidgetItem(source['name']))
        self.sources_table.setItem(row, 1, QTableWidgetItem(source.get('type', '-')))
        
        if test_status == 'perfect':
            st = '✅ 完美'
            color = QColor('#A5D6A7')
        elif test_status == 'good':
            st = '👍 良好'
            color = QColor('#C8E6C9')
        elif test_status == 'maybe_archive':
            st = '🔮 存档'
            color = QColor('#FFF9C4')
        elif test_status == 'webpage':
            st = '⚠️ 网页'
            color = QColor('#FFF3E0')
        elif test_status in ['error', 'exception']:
            st = '❌ 失败'
            color = QColor('#FFCDD2')
        else:
            st = '⚪ 可尝试'
            color = QColor('#E3F2FD')
        
        st_item = QTableWidgetItem(st)
        st_item.setBackground(color)
        self.sources_table.setItem(row, 2, st_item)
        
        conf_item = QTableWidgetItem(f'{confidence}%' if confidence > 0 else '-')
        self.sources_table.setItem(row, 3, conf_item)
        
        code = str(result.get('status_code', '-'))
        self.sources_table.setItem(row, 4, QTableWidgetItem(code))
        
        url_item = QTableWidgetItem(source['url'][:60] + '...')
        url_item.setToolTip(source['url'])
        self.sources_table.setItem(row, 5, url_item)
    
    def on_sources_finished(self, results):
        self.find_sources_btn.setEnabled(True)
        self.find_sources_btn.setText('🔍 智能嗅探源')
        
        available = [r for r in results if r.get('available', False)]
        self.log(f"🎉 完成！找到 {len(available)} 个可用源")
        
        if available:
            QMessageBox.information(self, '嗅探完成', 
                                   f'找到 {len(available)} 个可用源！\n\n双击可用源可直接使用。')
        else:
            QMessageBox.information(self, '嗅探完成', 
                                   '未找到明确可用的源，但仍可直接尝试下载！')
    
    def on_source_double_clicked(self, row, col):
        if row < len(self.table_sources):
            src = self.table_sources[row]
            self.selected_source_url = src['url']
            self.selected_source_name = src['name']
            self.url_input.setText(src['url'])
            self.log(f"📝 已选择源: {src['name']}")
            self.log("  (点击开始下载将使用此源)")
            self.tabs.setCurrentIndex(0)
    
    def is_search_page(self, url):
        search_patterns = [
            'google.com/search', 'bing.com/search', 'baidu.com/s',
            'yahoo.com/search', 'duckduckgo.com/', 'github.com/search',
        ]
        return any(p in url for p in search_patterns)
    
    def start_download(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, '警告', '请输入URL')
            return
        
        if self.is_search_page(url):
            reply = QMessageBox.question(
                self,
                '⚠️ 提示',
                '您选择的是一个搜索页面，可能无法下载到实际文件！\n\n确定要继续吗？',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.No:
                self.log("⚠️ 用户取消下载搜索页面")
                return
        
        save_path = self.save_path_label.text()
        if not os.path.exists(save_path):
            os.makedirs(save_path)
        
        download_id = str(uuid.uuid4())
        
        if self.selected_source_url:
            use_url = self.selected_source_url
            source_name = self.selected_source_name
            self.log(f"🎯 使用您选择的源: {source_name}")
        else:
            use_url = url
            source_name = '直接下载'
            
            if self.all_sources:
                candidates = []
                for i, src in enumerate(self.table_sources):
                    if i < len(self.source_results):
                        res = self.source_results[i]
                        conf = res.get('confidence', 0)
                        priority = src.get('priority', 999)
                        available = res.get('available', False)
                        
                        if available or conf > 0:
                            score = conf - priority
                            if self.is_search_page(src['url']):
                                score -= 100
                            candidates.append((score, src))
                
                if candidates:
                    candidates.sort(reverse=True, key=lambda x: x[0])
                    best = candidates[0][1]
                    use_url = best['url']
                    source_name = best['name']
                    self.log(f"🎯 智能选择: {source_name}")
        
        worker = ProDownloadWorker(
            download_id,
            use_url,
            save_path,
            self.thread_spin.value(),
            self.proxies,
            self.retry_spin.value()
        )
        
        worker.log.connect(self.log)
        worker.progress.connect(self.on_download_progress)
        worker.status.connect(self.on_download_status)
        worker.finished.connect(self.on_download_finished)
        
        self.active_downloads[download_id] = {
            'worker': worker,
            'url': use_url,
            'source': source_name,
            'row': self.download_table.rowCount()
        }
        
        self.add_download_row(download_id, use_url, source_name)
        worker.start()
    
    def add_download_row(self, download_id, url, source_name):
        row = self.download_table.rowCount()
        self.download_table.insertRow(row)
        
        filename = os.path.basename(urlparse(url).path) or '获取中...'
        self.download_table.setItem(row, 0, QTableWidgetItem(filename))
        self.download_table.setItem(row, 1, QTableWidgetItem('-'))
        self.download_table.setItem(row, 2, QTableWidgetItem('-'))
        
        bar = QProgressBar()
        bar.setValue(0)
        self.download_table.setCellWidget(row, 3, bar)
        
        self.download_table.setItem(row, 4, QTableWidgetItem('-'))
        self.download_table.setItem(row, 5, QTableWidgetItem('准备中'))
        self.download_table.setItem(row, 6, QTableWidgetItem(source_name))
        
        btn = QPushButton('取消')
        btn.clicked.connect(lambda: self.cancel_download(download_id))
        self.download_table.setCellWidget(row, 7, btn)
        
        self.active_downloads[download_id]['row'] = row
    
    def on_download_progress(self, download_id, downloaded, total, speed):
        if download_id not in self.active_downloads:
            return
        
        row = self.active_downloads[download_id]['row']
        if row >= self.download_table.rowCount():
            return
        
        if total > 0:
            pct = int((downloaded / total) * 100)
            bar = self.download_table.cellWidget(row, 3)
            if bar:
                bar.setValue(pct)
        
        self.download_table.setItem(row, 1, QTableWidgetItem(self.format_size(total)))
        self.download_table.setItem(row, 2, QTableWidgetItem(self.format_size(downloaded)))
        self.download_table.setItem(row, 4, QTableWidgetItem(self.format_speed(speed)))
    
    def on_download_status(self, download_id, status):
        if download_id not in self.active_downloads:
            return
        
        row = self.active_downloads[download_id]['row']
        if row < self.download_table.rowCount():
            self.download_table.setItem(row, 5, QTableWidgetItem(status))
    
    def on_download_finished(self, download_id, success, path):
        if download_id not in self.active_downloads:
            return
        
        row = self.active_downloads[download_id]['row']
        
        if row < self.download_table.rowCount():
            if success:
                bar = self.download_table.cellWidget(row, 3)
                if bar:
                    bar.setValue(100)
                self.download_table.setItem(row, 5, QTableWidgetItem('✅ 完成'))
                self.download_table.setCellWidget(row, 7, QLabel('已完成'))
            else:
                self.download_table.setItem(row, 5, QTableWidgetItem(f'❌ {path[:25]}'))
        
        del self.active_downloads[download_id]
    
    def cancel_download(self, download_id):
        if download_id in self.active_downloads:
            self.active_downloads[download_id]['worker'].cancel()
            self.log("⏹️ 下载已取消")
    
    def format_size(self, size):
        for u in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f'{size:.2f} {u}'
            size /= 1024
        return f'{size:.2f} PB'
    
    def format_speed(self, speed):
        for u in ['B/s', 'KB/s', 'MB/s', 'GB/s']:
            if speed < 1024:
                return f'{speed:.2f} {u}'
            speed /= 1024
        return f'{speed:.2f} TB/s'


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    window = SmartDownloaderPro()
    window.show()
    sys.exit(app.exec_())
