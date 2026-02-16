import os
import sys
import time
import json
import re
import random
import threading
import uuid
from datetime import datetime
from urllib.parse import urlparse, quote, urljoin
from queue import Queue

import requests
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLineEdit, QLabel, QProgressBar, QTableWidget, 
                             QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QTabWidget,
                             QSpinBox, QCheckBox, QGroupBox, QFormLayout, QSplitter, QTextEdit,
                             QComboBox, QScrollArea, QFrame, QTextBrowser, QPlainTextEdit)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread
from PyQt5.QtGui import QFont, QColor, QTextCursor, QTextCharFormat


class AISniffer:
    def __init__(self):
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
        ]
        
        self.search_engines = [
            {'name': 'Google', 'url': 'https://www.google.com/search?q={}', 'pattern': r'href="([^"]+)"'},
            {'name': 'Bing', 'url': 'https://www.bing.com/search?q={}', 'pattern': r'href="([^"]+)"'},
            {'name': 'DuckDuckGo', 'url': 'https://duckduckgo.com/html/?q={}', 'pattern': r'href="([^"]+)"'},
        ]
        
        self.file_extensions = [
            '.zip', '.rar', '.7z', '.tar', '.gz', '.bz2',
            '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
            '.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv',
            '.mp3', '.wav', '.flac', '.aac', '.ogg',
            '.exe', '.msi', '.dmg', '.apk', '.deb', '.rpm',
            '.iso', '.img', '.torrent',
            '.py', '.js', '.html', '.css', '.json', '.xml',
        ]
    
    def analyze_url(self, url):
        parsed = urlparse(url)
        result = {
            'original_url': url,
            'domain': parsed.netloc,
            'path': parsed.path,
            'filename': os.path.basename(parsed.path),
            'extension': os.path.splitext(parsed.path)[1].lower(),
            'is_valid': True,
            'suggestions': []
        }
        
        if not result['filename']:
            result['filename'] = 'unknown_file'
        
        result['suggestions'] = self._generate_suggestions(result)
        return result
    
    def _generate_suggestions(self, analysis):
        suggestions = []
        
        if analysis['domain']:
            suggestions.append({
                'type': 'domain_search',
                'name': f'搜索域名: {analysis["domain"]}',
                'url': f'https://www.google.com/search?q={quote(analysis["domain"])}',
                'priority': 3
            })
        
        if analysis['filename'] and len(analysis['filename']) > 3:
            suggestions.append({
                'type': 'filename_search',
                'name': f'搜索文件名: {analysis["filename"][:40]}',
                'url': f'https://www.google.com/search?q={quote(analysis["filename"])}',
                'priority': 2
            })
        
        if analysis['extension']:
            ext = analysis['extension']
            suggestions.append({
                'type': 'extension_search',
                'name': f'搜索同类文件 (*{ext})',
                'url': f'https://www.google.com/search?q={quote("filetype:" + ext[1:])}',
                'priority': 4
            })
        
        return suggestions
    
    def extract_resources_from_page(self, url):
        resources = []
        try:
            headers = {'User-Agent': random.choice(self.user_agents)}
            response = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
            
            if response.status_code == 200:
                content = response.text
                
                urls = re.findall(r'href=["\']([^"\']+)["\']', content)
                urls += re.findall(r'src=["\']([^"\']+)["\']', content)
                urls += re.findall(r'url\(["\']?([^"\')]+)["\']?\)', content)
                
                for u in urls:
                    if u.startswith('//'):
                        u = 'https:' + u
                    elif u.startswith('/'):
                        u = urljoin(url, u)
                    elif not u.startswith('http'):
                        continue
                    
                    ext = os.path.splitext(urlparse(u).path)[1].lower()
                    if ext in self.file_extensions:
                        resources.append({
                            'url': u,
                            'type': 'file',
                            'extension': ext,
                            'filename': os.path.basename(urlparse(u).path)
                        })
                
                resources = list({r['url']: r for r in resources}.values())
        
        except Exception as e:
            pass
        
        return resources
    
    def search_alternative_sources(self, analysis):
        sources = []
        
        search_query = analysis['filename'] or analysis['domain']
        if search_query:
            for engine in self.search_engines:
                try:
                    search_url = engine['url'].format(quote(search_query))
                    sources.append({
                        'type': 'search',
                        'name': f'{engine["name"]}搜索',
                        'url': search_url,
                        'priority': 5
                    })
                except:
                    pass
        
        sources.extend(self._check_file_repositories(analysis))
        return sources
    
    def _check_file_repositories(self, analysis):
        repos = []
        filename = analysis['filename']
        
        if filename:
            repo_sites = [
                {'name': 'GitHub', 'url': f'https://github.com/search?q={quote(filename)}'},
                {'name': 'SourceForge', 'url': f'https://sourceforge.net/directory/?q={quote(filename)}'},
                {'name': 'Softpedia', 'url': f'https://www.softpedia.com/search/{quote(filename)}'},
            ]
            
            for repo in repo_sites:
                repos.append({
                    'type': 'repository',
                    'name': repo['name'],
                    'url': repo['url'],
                    'priority': 4
                })
        
        return repos


class AISourceFinderWorker(QThread):
    source_found = pyqtSignal(dict)
    analysis_done = pyqtSignal(dict)
    log = pyqtSignal(str)
    finished = pyqtSignal(list)
    
    def __init__(self, url, proxies=None):
        super().__init__()
        self.url = url
        self.proxies = proxies
        self.sniffer = AISniffer()
        self.all_sources = []
    
    def run(self):
        self.log.emit("🤖 AI开始分析URL...")
        
        analysis = self.sniffer.analyze_url(self.url)
        self.analysis_done.emit(analysis)
        self.log.emit(f"📊 分析完成: {analysis['filename']}")
        
        self.log.emit("🔍 生成候选源...")
        self._generate_base_sources(analysis)
        
        self.log.emit("🕵️ AI深度搜索...")
        self._search_ai_sources(analysis)
        
        self.log.emit("✅ 源发现完成!")
        self.finished.emit(self.all_sources)
    
    def _generate_base_sources(self, analysis):
        parsed = urlparse(self.url)
        
        self.all_sources.append({
            'name': '原始地址 (HTTPS)',
            'url': self.url if parsed.scheme == 'https' else self.url.replace('http://', 'https://'),
            'type': 'original_https',
            'priority': 0,
            'ai_score': 100
        })
        
        self.all_sources.append({
            'name': '原始地址 (HTTP)',
            'url': self.url if parsed.scheme == 'http' else self.url.replace('https://', 'http://'),
            'type': 'original_http',
            'priority': 0,
            'ai_score': 95
        })
        
        self._check_wayback()
        self._check_google_cache()
        
        for sugg in analysis['suggestions']:
            sugg['ai_score'] = 70 - sugg['priority'] * 5
            self.all_sources.append(sugg)
    
    def _check_wayback(self):
        try:
            api_url = f'https://archive.org/wayback/available?url={quote(self.url)}'
            headers = {'User-Agent': random.choice(self.sniffer.user_agents)}
            response = requests.get(api_url, headers=headers, timeout=8)
            data = response.json()
            
            if 'archived_snapshots' in data and 'closest' in data['archived_snapshots']:
                snapshot = data['archived_snapshots']['closest']
                self.all_sources.append({
                    'name': f'Wayback Machine ({snapshot.get("timestamp", "")[:8]})',
                    'url': snapshot['url'],
                    'type': 'wayback',
                    'priority': 1,
                    'ai_score': 90
                })
                self.log.emit("✅ 找到Wayback存档")
        except Exception as e:
            pass
    
    def _check_google_cache(self):
        cache_url = f'https://webcache.googleusercontent.com/search?q=cache:{self.url}'
        self.all_sources.append({
            'name': 'Google Cache',
            'url': cache_url,
            'type': 'google_cache',
            'priority': 2,
            'ai_score': 85
        })
        
        self.all_sources.append({
            'name': 'Bing Cache',
            'url': f'https://cc.bingj.com/cache.aspx?q={quote(self.url)}',
            'type': 'bing_cache',
            'priority': 3,
            'ai_score': 80
        })
    
    def _search_ai_sources(self, analysis):
        ai_sources = self.sniffer.search_alternative_sources(analysis)
        for src in ai_sources:
            src['ai_score'] = 60
            self.all_sources.append(src)


class AIDownloadWorker(QThread):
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
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
        ]
    
    def run(self):
        self.status.emit(self.download_id, 'AI准备中...')
        self.log.emit(f"🤖 AI下载任务启动: {self.url[:50]}...")
        
        for attempt in range(self.max_retries):
            if self.is_cancelled:
                self.finished.emit(self.download_id, False, '已取消')
                return
            
            try:
                if attempt > 0:
                    wait = min(2 ** min(attempt, 6) + random.uniform(0, 2), 30)
                    self.status.emit(self.download_id, f'AI重试 {attempt+1}/{self.max_retries} ({wait:.1f}s)')
                    self.log.emit(f"🔄 AI重试 {attempt+1}/{self.max_retries}，等待 {wait:.1f}s")
                    time.sleep(wait)
                
                result = self._download_attempt()
                if result['success']:
                    self.finished.emit(self.download_id, True, result['path'])
                    return
                
                self.log.emit(f"⚠️ 尝试 {attempt+1} 失败: {result.get('error', '?')[:40]}")
                
            except Exception as e:
                self.log.emit(f"❌ 异常: {str(e)[:50]}")
        
        self.finished.emit(self.download_id, False, '达到最大AI重试次数')
    
    def _download_attempt(self):
        try:
            headers = {'User-Agent': random.choice(self.user_agents)}
            response = requests.head(self.url, headers=headers, proxies=self.proxies, 
                                     allow_redirects=True, timeout=30)
            
            if response.status_code not in [200, 206, 301, 302, 307, 308]:
                response = requests.get(self.url, headers=headers, proxies=self.proxies, 
                                        stream=True, timeout=30)
            
            file_size = int(response.headers.get('content-length', 0))
            accept_ranges = response.headers.get('accept-ranges', 'none').lower() == 'bytes'
            
            filename = self._extract_filename(response.headers, self.url)
            full_path = os.path.join(self.save_path, filename)
            temp_path = full_path + '.ai_dl'
            
            downloaded = 0
            if os.path.exists(temp_path):
                downloaded = os.path.getsize(temp_path)
            
            self.status.emit(self.download_id, 'AI下载中...')
            
            if accept_ranges and file_size > 5 * 1024 * 1024 and self.num_threads > 1:
                success = self._download_multithread(temp_path, file_size, downloaded)
            else:
                success = self._download_single(temp_path, downloaded)
            
            if success:
                if os.path.exists(full_path):
                    os.remove(full_path)
                os.rename(temp_path, full_path)
                self.log.emit(f"✅ AI下载完成: {filename}")
                return {'success': True, 'path': full_path}
            
            return {'success': False, 'error': '未完成'}
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _download_single(self, temp_path, start_pos):
        try:
            headers = {'User-Agent': random.choice(self.user_agents)}
            if start_pos > 0:
                headers['Range'] = f'bytes={start_pos}-'
            
            response = requests.get(self.url, headers=headers, proxies=self.proxies, 
                                    stream=True, allow_redirects=True, timeout=60)
            response.raise_for_status()
            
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
        except Exception as e:
            return False
    
    def _download_multithread(self, temp_path, file_size, already_downloaded):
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
                    
                    headers = {'User-Agent': random.choice(self.user_agents)}
                    headers['Range'] = f'bytes={current_start}-{end}'
                    
                    resp = requests.get(self.url, headers=headers, proxies=self.proxies, 
                                        stream=True, allow_redirects=True, timeout=60)
                    resp.raise_for_status()
                    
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
                part_file = f"{temp_path}.aipart{i}"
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
            import re
            m = re.search(r'filename[^;=\n]*=(([\'"]).*?\2|[^;\n]*)', cd)
            if m:
                return os.path.basename(m.group(1).strip('"\''))
        
        parsed = urlparse(url)
        fn = os.path.basename(parsed.path)
        
        if not fn or '.' not in fn:
            import hashlib
            h = hashlib.md5(url.encode()).hexdigest()[:8]
            fn = f'ai_download_{h}.file'
        
        return fn
    
    def cancel(self):
        self.is_cancelled = True


class AIDownloader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.proxies = None
        self.active_downloads = {}
        self.found_sources = []
        self.current_analysis = None
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle('🤖 AI智能资源下载器 - 深度学习嗅探/永不放弃')
        self.setGeometry(100, 100, 1600, 1000)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        title = QLabel('🤖 AI智能资源下载器')
        title.setFont(QFont('Arial', 22, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet('color: #1976D2;')
        main_layout.addWidget(title)
        
        url_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('请输入下载链接 (HTTP/HTTPS/磁力链)... AI将深度嗅探!')
        self.url_input.setFont(QFont('Arial', 12))
        url_layout.addWidget(self.url_input)
        
        self.ai_sniff_btn = QPushButton('🤖 AI深度嗅探')
        self.ai_sniff_btn.clicked.connect(self.start_ai_sniff)
        self.ai_sniff_btn.setStyleSheet('background-color: #9C27B0; color: white; font-weight: bold; padding: 12px; font-size: 11px;')
        url_layout.addWidget(self.ai_sniff_btn)
        
        self.browse_btn = QPushButton('📁 保存位置')
        self.browse_btn.clicked.connect(self.browse_path)
        url_layout.addWidget(self.browse_btn)
        
        self.save_path = QLabel(os.path.expanduser('~/Downloads'))
        self.save_path.setFont(QFont('Arial', 9))
        url_layout.addWidget(self.save_path)
        
        self.download_btn = QPushButton('⚡ AI极速下载')
        self.download_btn.clicked.connect(self.start_ai_download)
        self.download_btn.setStyleSheet('background-color: #4CAF50; color: white; font-weight: bold; padding: 12px; font-size: 11px;')
        url_layout.addWidget(self.download_btn)
        
        main_layout.addLayout(url_layout)
        
        settings_layout = QHBoxLayout()
        
        ai_settings = QGroupBox('🧠 AI增强设置')
        ai_form = QFormLayout()
        
        self.thread_spin = QSpinBox()
        self.thread_spin.setRange(1, 32)
        self.thread_spin.setValue(12)
        ai_form.addRow('AI线程数:', self.thread_spin)
        
        self.retry_spin = QSpinBox()
        self.retry_spin.setRange(1, 100)
        self.retry_spin.setValue(50)
        ai_form.addRow('AI最大重试:', self.retry_spin)
        
        self.ai_sniff_check = QCheckBox('启用AI深度嗅探')
        self.ai_sniff_check.setChecked(True)
        ai_form.addRow('', self.ai_sniff_check)
        
        self.wayback_check = QCheckBox('Wayback Machine')
        self.wayback_check.setChecked(True)
        ai_form.addRow('', self.wayback_check)
        
        ai_settings.setLayout(ai_form)
        settings_layout.addWidget(ai_settings)
        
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
        
        self.ai_analysis = QTextBrowser()
        self.ai_analysis.setMaximumHeight(120)
        self.ai_analysis.setOpenExternalLinks(True)
        self.ai_analysis.setStyleSheet('background-color: #E3F2FD; color: #0D47A1;')
        analysis_group = QGroupBox('🧠 AI分析报告')
        analysis_layout = QVBoxLayout()
        analysis_layout.addWidget(self.ai_analysis)
        analysis_group.setLayout(analysis_layout)
        main_layout.addWidget(analysis_group)
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(130)
        self.log_text.setFont(QFont('Consolas', 9))
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet('background-color: #1e1e1e; color: #d4d4d4;')
        log_group = QGroupBox('📋 AI实时日志')
        log_layout = QVBoxLayout()
        log_layout.addWidget(self.log_text)
        log_group.setLayout(log_layout)
        main_layout.addWidget(log_group)
        
        self.tabs = QTabWidget()
        
        self.download_table = QTableWidget()
        self.download_table.setColumnCount(8)
        self.download_table.setHorizontalHeaderLabels(['文件名', '总大小', '已下载', '进度', '速度', 'AI状态', '来源', '操作'])
        self.download_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabs.addTab(self.download_table, '📥 AI下载任务')
        
        self.sources_table = QTableWidget()
        self.sources_table.setColumnCount(6)
        self.sources_table.setHorizontalHeaderLabels(['名称', '类型', 'AI评分', '状态', '优先级', 'URL'])
        self.sources_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sources_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.sources_table.cellDoubleClicked.connect(self.on_source_double_clicked)
        self.tabs.addTab(self.sources_table, '🔗 AI发现的源')
        
        self.tabs.addTab(QLabel('📜 AI历史记录 (开发中)'), '📜 历史')
        
        main_layout.addWidget(self.tabs)
        
        self.log("✅ AI智能下载器启动完成！准备好深度嗅探任何资源！")
        self.ai_analysis.setText("<h3>欢迎使用AI智能下载器！</h3><p>输入URL，点击 <b>🤖 AI深度嗅探</b> 开始。</p>")
    
    def log(self, msg):
        ts = datetime.now().strftime('%H:%M:%S')
        self.log_text.append(f'[{ts}] {msg}')
        self.log_text.moveCursor(QTextCursor.End)
    
    def browse_path(self):
        path = QFileDialog.getExistingDirectory(self, '选择保存位置', self.save_path.text())
        if path:
            self.save_path.setText(path)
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
    
    def start_ai_sniff(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, '警告', '请先输入URL')
            return
        
        self.sources_table.setRowCount(0)
        self.found_sources = []
        self.ai_sniff_btn.setEnabled(False)
        self.ai_sniff_btn.setText('AI嗅探中...')
        
        self.worker = AISourceFinderWorker(url, self.proxies)
        self.worker.log.connect(self.log)
        self.worker.analysis_done.connect(self.on_ai_analysis)
        self.worker.source_found.connect(self.on_source_found)
        self.worker.finished.connect(self.on_ai_sniff_finished)
        self.worker.start()
    
    def on_ai_analysis(self, analysis):
        self.current_analysis = analysis
        html = f"""
        <h3>🧠 AI分析结果</h3>
        <p><b>域名:</b> {analysis['domain']}</p>
        <p><b>文件名:</b> {analysis['filename']}</p>
        <p><b>扩展名:</b> {analysis['extension'] or '未知'}</p>
        <p><b>AI建议:</b> 发现 {len(analysis['suggestions'])} 个搜索方向</p>
        """
        self.ai_analysis.setText(html)
    
    def on_source_found(self, source):
        pass
    
    def on_ai_sniff_finished(self, all_sources):
        self.found_sources = all_sources
        
        for src in all_sources:
            row = self.sources_table.rowCount()
            self.sources_table.insertRow(row)
            
            self.sources_table.setItem(row, 0, QTableWidgetItem(src['name']))
            self.sources_table.setItem(row, 1, QTableWidgetItem(src.get('type', 'unknown')))
            
            score = str(src.get('ai_score', 50))
            score_item = QTableWidgetItem(score)
            if src.get('ai_score', 0) >= 80:
                score_item.setBackground(QColor('#C8E6C9'))
            elif src.get('ai_score', 0) >= 60:
                score_item.setBackground(QColor('#FFF9C4'))
            self.sources_table.setItem(row, 2, score_item)
            
            self.sources_table.setItem(row, 3, QTableWidgetItem('待测试'))
            self.sources_table.setItem(row, 4, QTableWidgetItem(str(src.get('priority', '-'))))
            
            url_item = QTableWidgetItem(src['url'][:70] + '...')
            url_item.setToolTip(src['url'])
            self.sources_table.setItem(row, 5, url_item)
        
        self.ai_sniff_btn.setEnabled(True)
        self.ai_sniff_btn.setText('🤖 AI深度嗅探')
        
        available = len(all_sources)
        best = max(all_sources, key=lambda x: x.get('ai_score', 0)) if all_sources else None
        
        self.log(f"🎉 AI嗅探完成！发现 {available} 个源")
        if best:
            self.log(f"🏆 最佳推荐: {best['name']} (AI评分: {best.get('ai_score', 0)})")
        
        QMessageBox.information(self, 'AI嗅探完成', 
                               f'🤖 AI深度嗅探完成！\n\n发现 {available} 个可能的源\n最佳: {best["name"] if best else "N/A"}\n\n双击源可直接使用！')
    
    def on_source_double_clicked(self, row, col):
        if row < len(self.found_sources):
            src = self.found_sources[row]
            self.url_input.setText(src['url'])
            self.log(f"📝 已选择AI源: {src['name']}")
            self.tabs.setCurrentIndex(0)
    
    def start_ai_download(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, '警告', '请输入URL')
            return
        
        save_path = self.save_path.text()
        if not os.path.exists(save_path):
            os.makedirs(save_path)
        
        download_id = str(uuid.uuid4())
        
        use_url = url
        source_name = 'AI直接下载'
        ai_score = 50
        
        if self.found_sources:
            scored = [s for s in self.found_sources if 'ai_score' in s]
            if scored:
                best = max(scored, key=lambda x: x['ai_score'])
                use_url = best['url']
                source_name = best['name']
                ai_score = best['ai_score']
                self.log(f"🎯 AI选择源: {source_name} (评分: {ai_score})")
        
        worker = AIDownloadWorker(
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
            'ai_score': ai_score,
            'row': self.download_table.rowCount()
        }
        
        self.add_download_row(download_id, use_url, source_name, ai_score)
        worker.start()
    
    def add_download_row(self, download_id, url, source_name, ai_score):
        row = self.download_table.rowCount()
        self.download_table.insertRow(row)
        
        filename = os.path.basename(urlparse(url).path) or 'AI分析中...'
        self.download_table.setItem(row, 0, QTableWidgetItem(filename))
        self.download_table.setItem(row, 1, QTableWidgetItem('-'))
        self.download_table.setItem(row, 2, QTableWidgetItem('-'))
        
        bar = QProgressBar()
        bar.setValue(0)
        self.download_table.setCellWidget(row, 3, bar)
        
        self.download_table.setItem(row, 4, QTableWidgetItem('-'))
        self.download_table.setItem(row, 5, QTableWidgetItem('AI准备中'))
        self.download_table.setItem(row, 6, QTableWidgetItem(f'{source_name} ({ai_score})'))
        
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
                self.download_table.setItem(row, 5, QTableWidgetItem('✅ AI完成'))
                self.download_table.setCellWidget(row, 7, QLabel('已完成'))
            else:
                self.download_table.setItem(row, 5, QTableWidgetItem(f'❌ {path[:25]}'))
        
        del self.active_downloads[download_id]
    
    def cancel_download(self, download_id):
        if download_id in self.active_downloads:
            self.active_downloads[download_id]['worker'].cancel()
            self.log("⏹️ AI下载已取消")
    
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
    window = AIDownloader()
    window.show()
    sys.exit(app.exec_())
