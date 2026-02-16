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

import requests
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLineEdit, QLabel, QProgressBar, QTableWidget, 
                             QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QTabWidget,
                             QSpinBox, QCheckBox, QGroupBox, QFormLayout, QSplitter, QTextEdit,
                             QComboBox, QScrollArea, QFrame, QTextBrowser, QDialog, QDialogButtonBox)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread
from PyQt5.QtGui import QFont, QColor, QTextCursor


class EnhancedAIHelper:
    def __init__(self):
        self.api_config = {
            'doubao': {
                'enabled': False,
                'api_key': '',
                'api_url': 'https://ark.cn-beijing.volces.com/api/v3/chat/completions',
                'model': 'ep-20241203153359-7q2x4'
            },
            'qwen': {
                'enabled': False,
                'api_key': '',
                'api_url': 'https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation',
                'model': 'qwen-turbo'
            }
        }
        self.use_rules_engine = True
        self._load_config()
    
    def _load_config(self):
        config_file = 'ai_config.json'
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    saved = json.load(f)
                    for provider in ['doubao', 'qwen']:
                        if provider in saved:
                            self.api_config[provider]['api_key'] = saved[provider].get('api_key', '')
                            self.api_config[provider]['enabled'] = len(self.api_config[provider]['api_key']) > 0
            except:
                pass
    
    def _save_config(self):
        config_file = 'ai_config.json'
        saved = {}
        for provider in ['doubao', 'qwen']:
            saved[provider] = {'api_key': self.api_config[provider]['api_key']}
        try:
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(saved, f, ensure_ascii=False, indent=2)
        except:
            pass
    
    def set_api_key(self, provider, key):
        if provider in self.api_config:
            self.api_config[provider]['api_key'] = key
            self.api_config[provider]['enabled'] = len(key) > 0
            self._save_config()
    
    def analyze_with_ai(self, url, context=None):
        analysis = {
            'url': url,
            'ai_method': 'hybrid',
            'confidence': 0.85,
            'suggestions': [],
            'mirrors': []
        }
        
        parsed = urlparse(url)
        analysis['domain'] = parsed.netloc
        analysis['path'] = parsed.path
        analysis['filename'] = os.path.basename(parsed.path) or 'unknown_file'
        analysis['extension'] = os.path.splitext(parsed.path)[1].lower()
        
        rule_result = self._rule_based_analysis(url, analysis)
        analysis.update(rule_result)
        
        for provider_name, config in self.api_config.items():
            if config['enabled']:
                try:
                    ai_result = self._call_ai_api(provider_name, url, analysis)
                    if ai_result:
                        analysis['suggestions'].extend(ai_result.get('suggestions', []))
                        analysis['confidence'] = max(analysis['confidence'], ai_result.get('confidence', 0.5))
                except Exception as e:
                    pass
        
        return analysis
    
    def _rule_based_analysis(self, url, base):
        result = {'suggestions': [], 'mirrors': []}
        
        domain = base['domain']
        filename = base['filename']
        
        if 'github.com' in domain:
            result['mirrors'] = self._get_github_mirrors(url)
        
        if 'pypi.org' in domain:
            result['mirrors'] = self._get_pypi_mirrors(url)
        
        if filename and len(filename) > 3:
            result['suggestions'].append({
                'name': f'🔍 Bing: {filename[:35]}',
                'url': f'https://www.bing.com/search?q={quote(filename)}',
                'type': 'search',
                'priority': 5
            })
            result['suggestions'].append({
                'name': '🏪 GitHub 搜索',
                'url': f'https://github.com/search?q={quote(filename)}',
                'type': 'repository',
                'priority': 6
            })
        
        return result
    
    def _get_github_mirrors(self, url):
        mirrors = []
        prefixes = [
            'https://ghproxy.com/',
            'https://gh.api.99988866.xyz/',
            'https://mirror.ghproxy.com/',
            'https://ghproxy.net/',
            'https://mirror.ghproxy.com/',
            'https://gh.api.99988866.xyz/',
            'https://ghproxy.org/',
        ]
        for prefix in prefixes:
            mirrors.append({
                'name': f'GitHub镜像 ({prefix.split("//")[1].split("/")[0]})',
                'url': prefix + url,
                'type': 'github_mirror',
                'priority': 1
            })
        return mirrors
    
    def _get_pypi_mirrors(self, url):
        mirrors = []
        pypi_mirrors = [
            ('清华', 'https://pypi.tuna.tsinghua.edu.cn/simple/'),
            ('阿里', 'https://mirrors.aliyun.com/pypi/simple/'),
            ('腾讯', 'https://mirrors.cloud.tencent.com/pypi/simple/'),
            ('中科大', 'https://pypi.mirrors.ustc.edu.cn/simple/'),
        ]
        for name, prefix in pypi_mirrors:
            mirrors.append({
                'name': f'PyPI镜像 ({name})',
                'url': prefix,
                'type': 'pypi_mirror',
                'priority': 1
            })
        return mirrors
    
    def _call_ai_api(self, provider, url, analysis):
        config = self.api_config[provider]
        try:
            prompt = f"""
分析以下下载URL，提供替代源建议：
URL: {url}
文件名: {analysis['filename']}
域名: {analysis['domain']}

请以JSON格式返回：
{{
  "confidence": 0.0-1.0,
  "suggestions": [
    {{"name": "源名称", "url": "替代URL", "type": "mirror/search", "priority": 1-10}}
  ]
}}
"""
            if provider == 'doubao':
                headers = {'Authorization': f"Bearer {config['api_key']}", 'Content-Type': 'application/json'}
                data = {'model': config['model'], 'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0.3}
                resp = requests.post(config['api_url'], headers=headers, json=data, timeout=15)
                if resp.ok:
                    result = resp.json()
                    content = result['choices'][0]['message']['content']
                    return self._parse_ai_response(content)
            
            elif provider == 'qwen':
                headers = {'Authorization': f"Bearer {config['api_key']}", 'Content-Type': 'application/json'}
                data = {'model': config['model'], 'input': {'messages': [{'role': 'user', 'content': prompt}]}, 'parameters': {'temperature': 0.3}}
                resp = requests.post(config['api_url'], headers=headers, json=data, timeout=15)
                if resp.ok:
                    result = resp.json()
                    content = result['output']['text']
                    return self._parse_ai_response(content)
        
        except Exception as e:
            pass
        
        return None
    
    def _parse_ai_response(self, content):
        try:
            match = re.search(r'\{[\s\S]*\}', content)
            if match:
                return json.loads(match.group(0))
        except:
            pass
        return None


class GitHubOptimizer:
    @staticmethod
    def is_github_url(url):
        return 'github.com' in url.lower()
    
    @staticmethod
    def get_optimized_sources(url):
        sources = []
        parsed = urlparse(url)
        
        if 'github.com' in parsed.netloc:
            prefixes = [
                'https://ghproxy.com/',
                'https://gh.api.99988866.xyz/',
                'https://mirror.ghproxy.com/',
                'https://ghproxy.net/',
                'https://gh.api.99988866.xyz/',
                'https://mirror.ghproxy.com/',
            ]
            
            for prefix in prefixes:
                sources.append({
                    'name': f'GitHub镜像 ({prefix.split("//")[1].split("/")[0]})',
                    'url': prefix + url,
                    'type': 'github_mirror',
                    'priority': 1
                })
        
        return sources


class DownloadStabilityOptimizer:
    def __init__(self):
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2) AppleWebKit/605.1.15 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/121.0.0.0 Safari/537.36',
        ]
        self.request_strategies = [
            {'name': 'standard', 'method': 'head', 'timeout': 25},
            {'name': 'get_no_cache', 'method': 'get', 'timeout': 30, 'no_cache': True},
            {'name': 'range_test', 'method': 'get', 'timeout': 35, 'range': '0-1023'},
        ]
    
    def get_random_ua(self):
        return random.choice(self.user_agents)
    
    def get_headers(self, strategy=None):
        headers = {
            'User-Agent': self.get_random_ua(),
            'Accept': '*/*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        if strategy and strategy.get('no_cache'):
            headers['Cache-Control'] = 'no-cache'
            headers['Pragma'] = 'no-cache'
        
        if strategy and 'range' in strategy:
            headers['Range'] = strategy['range']
        
        return headers


class SourceFinderWorker(QThread):
    found = pyqtSignal(list)
    log = pyqtSignal(str)
    analysis_ready = pyqtSignal(dict)
    
    def __init__(self, url, proxies=None, use_wayback=True, ai_helper=None):
        super().__init__()
        self.url = url
        self.proxies = proxies
        self.use_wayback = use_wayback
        self.ai_helper = ai_helper or EnhancedAIHelper()
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
        ]
    
    def run(self):
        sources = []
        parsed = urlparse(self.url)
        
        analysis = self.ai_helper.analyze_with_ai(self.url) if self.ai_helper else {}
        self.analysis_ready.emit(analysis)
        
        is_github = 'github.com' in self.url
        is_gitlab = 'gitlab.com' in self.url
        
        sources.append({
            'name': '原始地址 (HTTPS)',
            'url': self.url if parsed.scheme == 'https' else self.url.replace('http://', 'https://'),
            'type': 'original_https',
            'priority': 0
        })
        
        sources.append({
            'name': '原始地址 (HTTP)',
            'url': self.url if parsed.scheme == 'http' else self.url.replace('https://', 'http://'),
            'type': 'original_http',
            'priority': 0
        })
        
        if is_github:
            self.log.emit("🔍 检测到 GitHub URL，专项优化中...")
            gh_sources = GitHubOptimizer.get_optimized_sources(self.url)
            for src in gh_sources:
                sources.append(src)
                self.log.emit(f"  → 添加: {src['name']}")
        
        if is_gitlab:
            self.log.emit("🔍 检测到 GitLab URL，添加镜像源...")
            gl_mirrors = [
                ('ghproxy.com (GitLab)', 'https://ghproxy.com/'),
            ]
            
            for name, prefix in gl_mirrors:
                mirrored_url = prefix + self.url
                sources.append({
                    'name': f'GitLab镜像 ({name})',
                    'url': mirrored_url,
                    'type': 'gitlab_mirror',
                    'priority': 1
                })
                self.log.emit(f"  → 添加: {name}")
        
        if self.use_wayback:
            try:
                api_url = f'https://archive.org/wayback/available?url={quote(self.url)}'
                headers = {'User-Agent': random.choice(self.user_agents)}
                resp = requests.get(api_url, headers=headers, timeout=8)
                data = resp.json()
                if 'archived_snapshots' in data and 'closest' in data['archived_snapshots']:
                    snap = data['archived_snapshots']['closest']
                    sources.append({
                        'name': f'Wayback Machine ({snap.get("timestamp", "")[:8]})',
                        'url': snap['url'],
                        'type': 'wayback',
                        'priority': 2
                    })
                    self.log.emit("✅ 找到Wayback存档")
            except:
                pass
        
        for sugg in analysis.get('suggestions', []):
            sources.append({
                'name': sugg['name'],
                'url': sugg['url'],
                'type': sugg.get('type', 'suggestion'),
                'priority': sugg.get('priority', 10)
            })
        
        self.found.emit(sources)


class SourceTester(QThread):
    tested = pyqtSignal(dict)
    finished = pyqtSignal(list)
    log = pyqtSignal(str)
    
    def __init__(self, sources, proxies=None):
        super().__init__()
        self.sources = sources
        self.proxies = proxies
        self.results = []
        self.optimizer = DownloadStabilityOptimizer()
        self.user_agents = self.optimizer.user_agents
    
    def run(self):
        self.log.emit("🧪 开始测试源可用性（稳定性优化中）...")
        threads = []
        lock = threading.Lock()
        
        def test_worker(source):
            result = self._test_single(source)
            with lock:
                self.results.append(result)
                self.tested.emit(result)
        
        for source in self.sources:
            if len(threads) >= 8:
                for t in threads:
                    t.join(timeout=12)
                threads = []
            t = threading.Thread(target=test_worker, args=(source,), daemon=True)
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join(timeout=18)
        
        self.log.emit(f"✅ 源测试完成，共测试 {len(self.results)} 个")
        self.finished.emit(self.results)
    
    def is_likely_webpage(self, headers, url):
        ctype = headers.get('content-type', '').lower()
        if any(w in ctype for w in ['text/html', 'application/xhtml']):
            return True
        
        parsed = urlparse(url)
        path = parsed.path.lower()
        if not path or path == '/' or '.' not in os.path.basename(path):
            return True
        
        return False
    
    def _test_single(self, source):
        result = {'source': source, 'available': False, 'error': None, 'status_code': None}
        
        is_github = 'github.com' in source['url'].lower()
        is_github_mirror = any(p in source['url'].lower() for p in ['ghproxy', 'mirror'])
        
        strategies = self.optimizer.request_strategies
        best_result = None
        
        for strategy in strategies:
            try:
                headers = self.optimizer.get_headers(strategy)
                
                if strategy['method'] == 'head':
                    response = requests.head(source['url'], headers=headers, proxies=self.proxies, 
                                           allow_redirects=True, timeout=strategy['timeout'])
                else:
                    response = requests.get(source['url'], headers=headers, proxies=self.proxies, 
                                          stream=True, allow_redirects=True, timeout=strategy['timeout'])
                
                is_web = self.is_likely_webpage(response.headers, source['url'])
                
                try:
                    chunk = next(response.iter_content(chunk_size=512), None)
                    has_content = chunk is not None and len(chunk) > 0
                except:
                    has_content = False
                finally:
                    response.close()
                
                score = 0
                if response.status_code in [200, 206]:
                    if not is_web and has_content:
                        score = 100
                    elif not is_web:
                        score = 80
                    elif not self.is_search_page(source['url']):
                        score = 40
                
                if not best_result or score > best_result.get('score', 0):
                    best_result = {
                        'available': score > 0,
                        'status': 'perfect' if score == 100 else 'ok' if score >= 80 else 'maybe' if score >= 40 else 'error',
                        'status_code': response.status_code,
                        'has_content': has_content,
                        'is_webpage': is_web,
                        'strategy_used': strategy['name'],
                        'score': score
                    }
                
                if score == 100:
                    break
            
            except Exception as e:
                if not best_result:
                    best_result = {'error': str(e)[:50], 'status': 'exception', 'available': False}
        
        if best_result:
            result.update(best_result)
        
        return result
    
    def is_search_page(self, url):
        search_patterns = [
            'google.com/search',
            'bing.com/search',
            'baidu.com/s',
            'yahoo.com/search',
            'duckduckgo.com/',
            'github.com/search',
        ]
        return any(p in url for p in search_patterns)


class SmartDownloadWorker(QThread):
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
        self.optimizer = DownloadStabilityOptimizer()
        self.user_agents = self.optimizer.user_agents
    
    def run(self):
        self.status.emit(self.download_id, '准备中...')
        self.log.emit(f"📥 开始下载: {self.url[:50]}...")
        
        for attempt in range(self.max_retries):
            if self.is_cancelled:
                self.finished.emit(self.download_id, False, '已取消')
                return
            
            try:
                if attempt > 0:
                    wait = min(2 ** min(attempt, 7) + random.uniform(0, 2.5), 45)
                    self.status.emit(self.download_id, f'重试 {attempt}/{self.max_retries} ({wait:.1f}s)')
                    self.log.emit(f"🔄 重试 {attempt+1}/{self.max_retries}，等待 {wait:.1f}s")
                    time.sleep(wait)
                
                result = self._download_once()
                if result['success']:
                    self.finished.emit(self.download_id, True, result['path'])
                    return
                
                self.log.emit(f"⚠️ 尝试 {attempt+1} 失败: {result.get('error', '?')[:50]}")
                
            except Exception as e:
                self.log.emit(f"❌ 异常: {str(e)[:60]}")
        
        self.finished.emit(self.download_id, False, '达到最大重试次数')
    
    def _download_once(self):
        try:
            strategy = random.choice(self.optimizer.request_strategies)
            headers = self.optimizer.get_headers(strategy)
            
            response = requests.head(self.url, headers=headers, proxies=self.proxies, 
                                   allow_redirects=True, timeout=30)
            
            if response.status_code not in [200, 206, 301, 302, 307, 308]:
                response = requests.get(self.url, headers=headers, proxies=self.proxies, 
                                      stream=True, timeout=30)
            
            file_size = int(response.headers.get('content-length', 0))
            accept_ranges = response.headers.get('accept-ranges', 'none').lower() == 'bytes'
            
            filename = self._extract_filename(response.headers, self.url)
            full_path = os.path.join(self.save_path, filename)
            temp_path = full_path + '.sddl'
            
            downloaded = 0
            if os.path.exists(temp_path):
                downloaded = os.path.getsize(temp_path)
            
            self.status.emit(self.download_id, '下载中...')
            
            if accept_ranges and file_size > 10 * 1024 * 1024 and self.num_threads > 1:
                success = self._download_multithread(temp_path, file_size, downloaded)
            else:
                success = self._download_single(temp_path, downloaded)
            
            if success:
                if os.path.exists(full_path):
                    os.remove(full_path)
                os.rename(temp_path, full_path)
                self.log.emit(f"✅ 下载完成: {filename}")
                return {'success': True, 'path': full_path}
            
            return {'success': False, 'error': '未完成'}
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _download_single(self, temp_path, start_pos):
        try:
            headers = self.optimizer.get_headers()
            if start_pos > 0:
                headers['Range'] = f'bytes={start_pos}-'
            
            response = requests.get(self.url, headers=headers, proxies=self.proxies, 
                                  stream=True, allow_redirects=True, timeout=120)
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
            num_threads = min(self.num_threads, 20)
            chunk_size = file_size // num_threads
            parts = []
            threads = []
            downloaded = already_downloaded
            start_time = time.time()
            lock = threading.Lock()
            
            def dl_chunk(start, end, part_file):
                nonlocal downloaded
                try:
                    current_start = start
                    if os.path.exists(part_file):
                        current_start += os.path.getsize(part_file)
                    
                    if current_start > end:
                        return
                    
                    headers = self.optimizer.get_headers()
                    headers['Range'] = f'bytes={current_start}-{end}'
                    
                    resp = requests.get(self.url, headers=headers, proxies=self.proxies, 
                                      stream=True, allow_redirects=True, timeout=120)
                    resp.raise_for_status()
                    
                    with open(part_file, 'ab' if current_start > start else 'wb') as f:
                        for chunk in resp.iter_content(chunk_size=524288):
                            if self.is_cancelled:
                                return
                            if chunk:
                                f.write(chunk)
                                with lock:
                                    downloaded += len(chunk)
                                speed = downloaded / (time.time() - start_time) if (time.time() - start_time) > 0 else 0
                                self.progress.emit(self.download_id, downloaded, file_size, speed)
                except Exception as e:
                    pass
            
            for i in range(num_threads):
                start = i * chunk_size
                end = file_size - 1 if i == num_threads - 1 else (i + 1) * chunk_size - 1
                part_file = f"{temp_path}.sdpart{i}"
                parts.append(part_file)
                
                t = threading.Thread(target=dl_chunk, args=(start, end, part_file), daemon=True)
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
            fn = f'smart_download_{h}.file'
        
        return fn
    
    def cancel(self):
        self.is_cancelled = True


class SmartDownloader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.proxies = None
        self.active_downloads = {}
        self.all_sources = []
        self.source_results = []
        self.table_sources = []
        self.selected_source_url = None
        self.selected_source_name = None
        self.ai_helper = EnhancedAIHelper()
        self.optimizer = DownloadStabilityOptimizer()
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle('🚀 Smart Downloader - 智能下载器 (优化版)')
        self.setGeometry(100, 100, 1500, 950)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        title = QLabel('🚀 Smart Downloader - 智能下载器 (优化版)')
        title.setFont(QFont('Arial', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet('color: #1565C0;')
        main_layout.addWidget(title)
        
        url_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('请输入下载链接 (HTTP/HTTPS)...')
        self.url_input.setFont(QFont('Arial', 12))
        url_layout.addWidget(self.url_input)
        
        self.find_sources_btn = QPushButton('🔍 查找源')
        self.find_sources_btn.clicked.connect(self.start_find_sources)
        self.find_sources_btn.setStyleSheet('background-color: #1976D2; color: white; font-weight: bold; padding: 10px;')
        url_layout.addWidget(self.find_sources_btn)
        
        self.browse_btn = QPushButton('📁 保存位置')
        self.browse_btn.clicked.connect(self.browse_path)
        url_layout.addWidget(self.browse_btn)
        
        self.save_path = QLabel(os.path.expanduser('~/Downloads'))
        self.save_path.setFont(QFont('Arial', 9))
        url_layout.addWidget(self.save_path)
        
        self.clear_selection_btn = QPushButton('❌ 清除选择')
        self.clear_selection_btn.clicked.connect(self.clear_selection)
        self.clear_selection_btn.setStyleSheet('background-color: #FFC107; color: black; padding: 10px;')
        url_layout.addWidget(self.clear_selection_btn)
        
        self.download_btn = QPushButton('⚡ 开始下载')
        self.download_btn.clicked.connect(self.start_download)
        self.download_btn.setStyleSheet('background-color: #4CAF50; color: white; font-weight: bold; padding: 10px; font-size: 11px;')
        url_layout.addWidget(self.download_btn)
        
        main_layout.addLayout(url_layout)
        
        settings_layout = QHBoxLayout()
        
        dl_settings = QGroupBox('⚙️ 下载设置')
        dl_form = QFormLayout()
        
        self.thread_spin = QSpinBox()
        self.thread_spin.setRange(1, 32)
        self.thread_spin.setValue(10)
        dl_form.addRow('线程数:', self.thread_spin)
        
        self.retry_spin = QSpinBox()
        self.retry_spin.setRange(1, 100)
        self.retry_spin.setValue(30)
        dl_form.addRow('最大重试:', self.retry_spin)
        
        self.wayback_check = QCheckBox('Wayback Machine')
        self.wayback_check.setChecked(True)
        dl_form.addRow('', self.wayback_check)
        
        dl_settings.setLayout(dl_form)
        settings_layout.addWidget(dl_settings)
        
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
        
        self.ai_info = QTextBrowser()
        self.ai_info.setMaximumHeight(100)
        self.ai_info.setOpenExternalLinks(True)
        self.ai_info.setStyleSheet('background-color: #E8F5E9; color: #2E7D32;')
        ai_group = QGroupBox('🧠 智能分析')
        ai_layout = QVBoxLayout()
        ai_layout.addWidget(self.ai_info)
        ai_group.setLayout(ai_layout)
        main_layout.addWidget(ai_group)
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(120)
        self.log_text.setFont(QFont('Consolas', 9))
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet('background-color: #1e1e1e; color: #d4d4d4;')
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
        self.sources_table.setColumnCount(5)
        self.sources_table.setHorizontalHeaderLabels(['名称', '类型', '状态', '状态码', 'URL'])
        self.sources_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sources_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.sources_table.cellDoubleClicked.connect(self.on_source_double_clicked)
        self.tabs.addTab(self.sources_table, '🔗 可用源')
        
        self.tabs.addTab(QLabel('📜 历史记录 (开发中)'), '📜 历史')
        
        main_layout.addWidget(self.tabs)
        
        self.log("✅ Smart Downloader (优化版) 启动完成！")
        self.ai_info.setText("<h3>欢迎使用 Smart Downloader (优化版)！</h3>"
                            "<p>输入URL，点击 <b>🔍 查找源</b> 来发现可用的下载源。</p>"
                            "<p><b>优化内容：</b> GitHub专项优化、下载稳定性增强、AI功能升级</p>")
    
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
        self.find_sources_btn.setText('查找中...')
        
        self.log("🧠 开始智能分析...")
        
        self.finder = SourceFinderWorker(
            url, 
            self.proxies, 
            self.wayback_check.isChecked(), 
            self.ai_helper
        )
        self.finder.log.connect(self.log)
        self.finder.analysis_ready.connect(self.on_analysis_ready)
        self.finder.found.connect(self.on_sources_found)
        self.finder.start()
    
    def on_analysis_ready(self, analysis):
        html = f"""
        <h3>🧠 智能分析结果</h3>
        <p><b>域名:</b> {analysis.get('domain', 'N/A')}</p>
        <p><b>文件名:</b> {analysis.get('filename', 'N/A')}</p>
        <p><b>扩展名:</b> {analysis.get('extension', 'N/A') or '未知'}</p>
        <p><b>AI方法:</b> {analysis.get('ai_method', 'hybrid')}</p>
        <p><b>发现 {len(analysis.get('suggestions', []))} 个智能建议，{len(analysis.get('mirrors', []))} 个镜像</b></p>
        """
        self.ai_info.setText(html)
    
    def on_sources_found(self, sources):
        self.all_sources = sources
        self.log(f"📋 生成了 {len(sources)} 个候选源")
        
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
        
        is_web = result.get('is_webpage', False)
        status_code = result.get('status_code', None)
        test_status = result.get('status', 'unknown')
        strategy = result.get('strategy_used', '-')
        
        self.sources_table.setItem(row, 0, QTableWidgetItem(source['name']))
        self.sources_table.setItem(row, 1, QTableWidgetItem(source['type']))
        
        if test_status == 'perfect':
            status_text = '✅ 完美'
            status_item = QTableWidgetItem(status_text)
            status_item.setBackground(QColor('#A5D6A7'))
        elif test_status == 'ok':
            status_text = '👍 可用'
            status_item = QTableWidgetItem(status_text)
            status_item.setBackground(QColor('#C8E6C9'))
        elif test_status == 'maybe':
            status_text = '🤔 可尝试'
            status_item = QTableWidgetItem(status_text)
            status_item.setBackground(QColor('#FFF9C4'))
        elif test_status == 'webpage':
            status_text = '⚠️ 网页'
            status_item = QTableWidgetItem(status_text)
            status_item.setBackground(QColor('#FFF3E0'))
        elif test_status in ['error', 'exception']:
            status_text = '❌ 失败(仍可尝试)'
            status_item = QTableWidgetItem(status_text)
            status_item.setBackground(QColor('#FFCDD2'))
        else:
            status_text = '⚪ 可尝试'
            status_item = QTableWidgetItem(status_text)
            status_item.setBackground(QColor('#E3F2FD'))
        
        self.sources_table.setItem(row, 2, status_item)
        
        code = str(status_code) if status_code else '-'
        self.sources_table.setItem(row, 3, QTableWidgetItem(code))
        
        url_item = QTableWidgetItem(source['url'][:60] + '...')
        url_item.setToolTip(source['url'])
        self.sources_table.setItem(row, 4, url_item)
    
    def on_sources_finished(self, results):
        self.find_sources_btn.setEnabled(True)
        self.find_sources_btn.setText('🔍 查找源')
        
        available = [r for r in results if r.get('available', False)]
        self.log(f"🎉 完成！找到 {len(available)} 个可用源")
        
        if available:
            QMessageBox.information(self, '查找完成', 
                                   f'找到 {len(available)} 个可用源！\n\n双击可用源可直接使用。')
        else:
            QMessageBox.information(self, '查找完成', 
                                   '未找到明确可用的源，但仍可尝试直接下载。')
    
    def on_source_double_clicked(self, row, col):
        if row < len(self.table_sources):
            src = self.table_sources[row]
            self.selected_source_url = src['url']
            self.selected_source_name = src['name']
            self.url_input.setText(src['url'])
            self.log(f"📝 已选择源: {src['name']}")
            self.log("  (点击开始下载将使用此源，不会被覆盖)")
            self.tabs.setCurrentIndex(0)
    
    def is_search_page(self, url):
        search_patterns = [
            'google.com/search',
            'bing.com/search',
            'baidu.com/s',
            'yahoo.com/search',
            'duckduckgo.com/',
            'github.com/search',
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
        
        save_path = self.save_path.text()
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
                        test_status = res.get('status', 'unknown')
                        src_priority = src.get('priority', 999)
                        
                        score = 0
                        if test_status == 'perfect':
                            score = 100
                        elif test_status == 'ok':
                            score = 80
                        elif test_status == 'maybe':
                            score = 60
                        elif test_status == 'error':
                            score = 40
                        elif test_status == 'exception':
                            score = 20
                        
                        if not self.is_search_page(src['url']) and score > 0:
                            candidates.append((score - src_priority, src))
                
                if candidates:
                    candidates.sort(reverse=True, key=lambda x: x[0])
                    best = candidates[0][1]
                    use_url = best['url']
                    source_name = best['name']
                    self.log(f"🎯 使用源: {source_name}")
        
        worker = SmartDownloadWorker(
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
    window = SmartDownloader()
    window.show()
    sys.exit(app.exec_())
