import requests
import re
import sqlite3
import time
import json
import os
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, quote_plus
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import queue
import string
import gc
import psutil
from collections import deque
import weakref
import pickle
from datetime import datetime, timedelta

class EnhancedResumableYouTubeScraper:
    def __init__(self, db_name="all_channels.db", max_workers=20, memory_limit_mb=2048):
        self.db_name = db_name
        self.max_workers = max_workers
        self.memory_limit_mb = memory_limit_mb
        
        # Resume state files
        self.state_dir = "scraper_state"
        self.progress_file = os.path.join(self.state_dir, "progress.json")
        self.queue_file = os.path.join(self.state_dir, "pending_channels.pkl")
        self.processed_file = os.path.join(self.state_dir, "processed_urls.pkl")
        
        # Create state directory
        os.makedirs(self.state_dir, exist_ok=True)
        
        # Progress tracking - initialize early
        self.session_start_time = datetime.now()
        self.last_save_time = datetime.now()
        self.save_interval = 300  # Save state every 5 minutes
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        
        self.setup_database()
        self.load_resume_state()
        
        # Memory-efficient data structures
        self.channel_queue = queue.Queue(maxsize=1000)
        self.lock = threading.Lock()
        
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        ]
    
    def setup_database(self):
        """Initialize SQLite database with enhanced resume capabilities"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        # Main channels table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE,
                found_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                source TEXT,
                status TEXT DEFAULT 'discovered'
            )
        ''')
        
        # Processed URLs table for resume capability
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS processed_urls (
                url TEXT PRIMARY KEY,
                processed_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                session_id TEXT,
                status TEXT DEFAULT 'completed'
            )
        ''')
        
        # Search progress table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS search_progress (
                search_term TEXT PRIMARY KEY,
                completed_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                channels_found INTEGER DEFAULT 0,
                session_id TEXT
            )
        ''')
        
        # Session tracking table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                end_time TIMESTAMP,
                status TEXT DEFAULT 'active',
                channels_processed INTEGER DEFAULT 0,
                channels_saved INTEGER DEFAULT 0
            )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_url ON channels(url)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_processed_url ON processed_urls(url)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_search_term ON search_progress(search_term)')
        
        # Optimize database
        cursor.execute('PRAGMA journal_mode = WAL')
        cursor.execute('PRAGMA synchronous = NORMAL')
        cursor.execute('PRAGMA cache_size = 20000')
        cursor.execute('PRAGMA temp_store = MEMORY')
        
        conn.commit()
        conn.close()
        print("✅ Database initialized with enhanced resume capabilities")
    
    def generate_session_id(self):
        """Generate unique session ID"""
        return f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{random.randint(1000, 9999)}"
    
    def save_resume_state(self):
        """Save current state for resumability"""
        try:
            # Save progress info
            progress_data = {
                'session_id': getattr(self, 'session_id', None),
                'last_save_time': datetime.now().isoformat(),
                'processed_count': getattr(self, 'processed_count', 0),
                'saved_count': getattr(self, 'saved_count', 0),
                'current_search_index': getattr(self, 'current_search_index', 0),
                'memory_usage': self.get_memory_usage()
            }
            
            with open(self.progress_file, 'w') as f:
                json.dump(progress_data, f, indent=2)
            
            # Save processed URLs (sample for memory efficiency)
            if hasattr(self, 'processed_urls') and len(self.processed_urls) > 0:
                # Save only recent processed URLs to manage file size
                recent_urls = list(self.processed_urls)[-10000:]  # Keep last 10k
                with open(self.processed_file, 'wb') as f:
                    pickle.dump(recent_urls, f)
            
            print(f"💾 State saved at {datetime.now().strftime('%H:%M:%S')}")
            
        except Exception as e:
            print(f"⚠️ Error saving state: {e}")
    
    def load_resume_state(self):
        """Load previous state for resuming"""
        try:
            # Load progress info
            if os.path.exists(self.progress_file):
                with open(self.progress_file, 'r') as f:
                    progress_data = json.load(f)
                
                self.session_id = progress_data.get('session_id')
                self.processed_count = progress_data.get('processed_count', 0)
                self.saved_count = progress_data.get('saved_count', 0)
                self.current_search_index = progress_data.get('current_search_index', 0)
                
                print(f"📂 Loaded previous session: {self.session_id}")
                print(f"📊 Previous progress: {self.processed_count} processed, {self.saved_count} saved")
            else:
                self.session_id = self.generate_session_id()
                self.processed_count = 0
                self.saved_count = 0
                self.current_search_index = 0
                print(f"🆕 Starting new session: {self.session_id}")
            
            # Load processed URLs
            self.processed_urls = set()
            if os.path.exists(self.processed_file):
                with open(self.processed_file, 'rb') as f:
                    recent_urls = pickle.load(f)
                    self.processed_urls.update(recent_urls)
                print(f"📂 Loaded {len(self.processed_urls)} processed URLs from previous session")
            
            # Create session record
            self.create_session_record()
            
        except Exception as e:
            print(f"⚠️ Error loading state: {e}")
            self.session_id = self.generate_session_id()
            self.processed_count = 0
            self.saved_count = 0
            self.current_search_index = 0
            self.processed_urls = set()
    
    def create_session_record(self):
        """Create or update session record in database"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO sessions 
                (session_id, start_time, status, channels_processed, channels_saved)
                VALUES (?, ?, 'active', ?, ?)
            ''', (self.session_id, self.session_start_time, self.processed_count, self.saved_count))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"⚠️ Error creating session record: {e}")
    
    def update_session_record(self):
        """Update session record with current progress"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE sessions 
                SET channels_processed = ?, channels_saved = ?
                WHERE session_id = ?
            ''', (self.processed_count, self.saved_count, self.session_id))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"⚠️ Error updating session record: {e}")
    
    def mark_session_complete(self):
        """Mark session as completed"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE sessions 
                SET end_time = ?, status = 'completed'
                WHERE session_id = ?
            ''', (datetime.now(), self.session_id))
            
            conn.commit()
            conn.close()
            print(f"✅ Session {self.session_id} marked as completed")
        except Exception as e:
            print(f"⚠️ Error marking session complete: {e}")
    
    def get_completed_search_terms(self):
        """Get list of search terms already completed"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('SELECT search_term FROM search_progress')
            completed = {row[0] for row in cursor.fetchall()}
            
            conn.close()
            return completed
        except Exception as e:
            print(f"⚠️ Error getting completed search terms: {e}")
            return set()
    
    def mark_search_term_complete(self, search_term, channels_found):
        """Mark a search term as completed"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO search_progress 
                (search_term, channels_found, session_id)
                VALUES (?, ?, ?)
            ''', (search_term, channels_found, self.session_id))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"⚠️ Error marking search term complete: {e}")
    
    def get_memory_usage(self):
        """Get current memory usage in MB"""
        try:
            process = psutil.Process(os.getpid())
            return process.memory_info().rss / 1024 / 1024
        except:
            return 0
    
    def periodic_save(self):
        """Periodically save state during operation"""
        current_time = datetime.now()
        if (current_time - self.last_save_time).seconds >= self.save_interval:
            self.save_resume_state()
            self.update_session_record()
            self.last_save_time = current_time
    
    def load_search_terms_from_file(self, filename):
        """Load search terms from file with resume capability"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read().strip()
            
            # Parse comma-separated or line-by-line format
            if ',' in content:
                terms = [term.strip() for term in content.split(',') if term.strip()]
            else:
                terms = [line.strip() for line in content.split('\n') if line.strip()]
            
            # Remove duplicates while preserving order
            unique_terms = []
            seen = set()
            for term in terms:
                if term.lower() not in seen:
                    unique_terms.append(term)
                    seen.add(term.lower())
            
            # Filter out already completed terms for resume capability
            completed_terms = self.get_completed_search_terms()
            remaining_terms = [term for term in unique_terms if term not in completed_terms]
            
            print(f"📂 Loaded {len(unique_terms)} total search terms from {filename}")
            print(f"✅ {len(completed_terms)} terms already completed")
            print(f"🔄 {len(remaining_terms)} terms remaining to process")
            
            return remaining_terms
            
        except Exception as e:
            print(f"❌ Error loading search terms from {filename}: {e}")
            return []
    
    def create_session(self):
        """Create a new session with random user agent"""
        session = requests.Session()
        session.headers.update({
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        return session
    
    def youtube_search_direct(self, query, max_results=50):
        """YouTube search with resume-aware processing"""
        try:
            session = self.create_session()
            search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
            
            response = session.get(search_url, timeout=15)
            response.raise_for_status()
            
            channel_urls = set()
            page_content = response.text
            
            # Extract channel URLs
            patterns = [
                r'"browseEndpoint":\{"browseId":"(UC[^"]+)"',
                r'/channel/(UC[A-Za-z0-9_-]+)',
                r'/@([A-Za-z0-9_.-]+)',
                r'/c/([A-Za-z0-9_.-]+)',
                r'/user/([A-Za-z0-9_.-]+)'
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, page_content)
                for match in matches[:max_results//len(patterns)]:
                    if len(channel_urls) >= max_results:
                        break
                    
                    if pattern.startswith('"browseEndpoint"') or pattern.startswith('/channel/'):
                        channel_urls.add(f"https://www.youtube.com/channel/{match}")
                    elif pattern.startswith('/@'):
                        channel_urls.add(f"https://www.youtube.com/@{match}")
                    elif pattern.startswith('/c/'):
                        channel_urls.add(f"https://www.youtube.com/c/{match}")
                    else:
                        channel_urls.add(f"https://www.youtube.com/user/{match}")
            
            valid_channels = [url for url in channel_urls if self.is_youtube_channel_url(url)]
            
            # Mark search term as completed
            self.mark_search_term_complete(query, len(valid_channels))
            
            print(f"🔍 Search '{query}': found {len(valid_channels)} channels")
            return valid_channels
            
        except Exception as e:
            print(f"❌ Error searching '{query}': {e}")
            return []
        finally:
            if 'session' in locals():
                session.close()
    
    def is_youtube_channel_url(self, url):
        """Check if URL is a valid YouTube channel URL"""
        if not url or 'youtube.com' not in url:
            return False
            
        youtube_patterns = [
            r'youtube\.com/channel/[^/\s]+',
            r'youtube\.com/c/[^/\s]+', 
            r'youtube\.com/@[^/\s]+',
            r'youtube\.com/user/[^/\s]+'
        ]
        
        for pattern in youtube_patterns:
            if re.search(pattern, url):
                exclude_patterns = [
                    r'/watch\?', r'/playlist\?', r'/results\?', r'/feed/', r'/trending'
                ]
                
                for exclude in exclude_patterns:
                    if re.search(exclude, url):
                        return False
                return True
        return False
    
    def validate_channel_url_fast(self, channel_url):
        """Fast channel validation"""
        try:
            session = self.create_session()
            response = session.head(channel_url, timeout=5)
            
            if response.status_code in [200, 301, 302]:
                return {'url': channel_url, 'status': 'valid'}
            return None
                
        except Exception:
            return None
    
    def save_to_db(self, channel_data):
        """Save channel to database with source tracking (thread-safe)"""
        try:
            # Use a separate connection per thread for thread safety
            conn = sqlite3.connect(self.db_name, timeout=30.0)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR IGNORE INTO channels (url, source)
                VALUES (?, ?)
            ''', (channel_data['url'], channel_data.get('source', 'search')))
            
            was_inserted = cursor.rowcount > 0
            conn.commit()
            conn.close()
            return was_inserted
            
        except Exception as e:
            print(f"❌ Error saving to database: {e}")
            return False
    
    def save_channels_batch(self, channels_data):
        """Save multiple channels to database in a single transaction (thread-safe)"""
        try:
            if not channels_data:
                return 0
            
            conn = sqlite3.connect(self.db_name, timeout=30.0)
            cursor = conn.cursor()
            
            # Prepare data for batch insert
            insert_data = [(ch['url'], ch.get('source', 'search')) for ch in channels_data]
            
            cursor.executemany('''
                INSERT OR IGNORE INTO channels (url, source)
                VALUES (?, ?)
            ''', insert_data)
            
            inserted_count = cursor.rowcount
            conn.commit()
            conn.close()
            return inserted_count
            
        except Exception as e:
            print(f"❌ Error batch saving to database: {e}")
            return 0
    
    def mark_url_processed(self, url):
        """Mark URL as processed in both memory and database"""
        try:
            with self.lock:
                self.processed_urls.add(url)
            
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR IGNORE INTO processed_urls (url, session_id)
                VALUES (?, ?)
            ''', (url, self.session_id))
            conn.commit()
            conn.close()
        except Exception:
            pass
    
    def is_url_processed(self, url):
        """Check if URL was already processed"""
        # Check memory first (faster)
        if url in self.processed_urls:
            return True
        
        # Check database
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM processed_urls WHERE url = ? LIMIT 1', (url,))
            result = cursor.fetchone() is not None
            conn.close()
            
            if result:
                self.processed_urls.add(url)  # Cache in memory
            
            return result
        except Exception:
            return False
    
    def get_database_stats(self):
        """Get comprehensive database statistics"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            # Total channels
            cursor.execute('SELECT COUNT(*) FROM channels')
            total_channels = cursor.fetchone()[0]
            
            # Recent additions (last hour)
            cursor.execute('SELECT COUNT(*) FROM channels WHERE found_date >= datetime("now", "-1 hour")')
            recent_additions = cursor.fetchone()[0]
            
            # Session stats
            cursor.execute('SELECT COUNT(*) FROM sessions WHERE status = "active"')
            active_sessions = cursor.fetchone()[0]
            
            # Search progress
            cursor.execute('SELECT COUNT(*) FROM search_progress')
            completed_searches = cursor.fetchone()[0]
            
            # Database size
            cursor.execute('PRAGMA page_count')
            page_count = cursor.fetchone()[0]
            cursor.execute('PRAGMA page_size')
            page_size = cursor.fetchone()[0]
            db_size_mb = (page_count * page_size) / (1024 * 1024)
            
            conn.close()
            
            return {
                'total_channels': total_channels,
                'recent_additions': recent_additions,
                'active_sessions': active_sessions,
                'completed_searches': completed_searches,
                'database_size_mb': db_size_mb
            }
        except Exception as e:
            print(f"❌ Error getting database stats: {e}")
            return {}
    
    def process_search_term_parallel(self, search_term):
        """Process a single search term with parallel channel validation"""
        try:
            print(f"🔍 Processing: '{search_term}'")
            
            # Search for channels
            found_channels = self.youtube_search_direct(search_term)
            
            if not found_channels:
                return 0, 0
            
            # Filter out already processed channels
            unprocessed_channels = [url for url in found_channels if not self.is_url_processed(url)]
            
            if not unprocessed_channels:
                print(f"  ✅ All {len(found_channels)} channels already processed")
                return 0, 0
            
            print(f"  🎯 Found {len(found_channels)} channels, {len(unprocessed_channels)} new")
            
            # Parallel validation of channels
            validated_count = 0
            saved_count = 0
            
            with ThreadPoolExecutor(max_workers=min(self.max_workers, len(unprocessed_channels))) as executor:
                # Submit validation tasks
                future_to_url = {
                    executor.submit(self.validate_and_save_channel, url, search_term): url 
                    for url in unprocessed_channels
                }
                
                # Process completed validations
                for future in as_completed(future_to_url):
                    url = future_to_url[future]
                    try:
                        was_saved = future.result()
                        if was_saved:
                            saved_count += 1
                        validated_count += 1
                        
                        # Mark as processed
                        self.mark_url_processed(url)
                        
                        with self.lock:
                            self.processed_count += 1
                            if was_saved:
                                self.saved_count += 1
                        
                    except Exception as e:
                        print(f"  ⚠️ Error validating {url}: {e}")
                        # Still mark as processed to avoid retry
                        self.mark_url_processed(url)
                        with self.lock:
                            self.processed_count += 1
            
            print(f"  ✅ Validated: {validated_count}, Saved: {saved_count}")
            return validated_count, saved_count
            
        except Exception as e:
            print(f"  ❌ Error processing '{search_term}': {e}")
            return 0, 0
    
    def validate_and_save_channel(self, channel_url, search_term):
        """Validate and save a single channel (thread-safe)"""
        try:
            # Validate channel
            channel_info = self.validate_channel_url_fast(channel_url)
            if channel_info:
                channel_info['source'] = f"search:{search_term}"
                return self.save_to_db(channel_info)
            return False
        except Exception:
            return False
    
    def validate_channels_batch(self, channel_urls, search_term, batch_size=20):
        """Validate multiple channels in parallel and save in batches"""
        try:
            if not channel_urls:
                return 0, 0
            
            validated_channels = []
            total_validated = 0
            total_saved = 0
            
            # Process in smaller batches to manage memory
            for i in range(0, len(channel_urls), batch_size):
                batch_urls = channel_urls[i:i + batch_size]
                batch_validated = []
                
                # Parallel validation of batch
                with ThreadPoolExecutor(max_workers=min(self.max_workers, len(batch_urls))) as executor:
                    future_to_url = {
                        executor.submit(self.validate_channel_url_fast, url): url 
                        for url in batch_urls
                    }
                    
                    for future in as_completed(future_to_url):
                        url = future_to_url[future]
                        try:
                            channel_info = future.result()
                            if channel_info:
                                channel_info['source'] = f"search:{search_term}"
                                batch_validated.append(channel_info)
                            total_validated += 1
                        except Exception as e:
                            print(f"    ⚠️ Validation error for {url}: {e}")
                            total_validated += 1
                
                # Batch save validated channels
                if batch_validated:
                    saved_count = self.save_channels_batch(batch_validated)
                    total_saved += saved_count
                
                # Mark all URLs as processed
                for url in batch_urls:
                    self.mark_url_processed(url)
            
            return total_validated, total_saved
            
        except Exception as e:
            print(f"    ❌ Error in batch validation: {e}")
            return 0, 0
    
    def run_parallel_searches(self, search_terms_batch):
        """Run multiple searches in parallel"""
        try:
            all_results = {}
            
            with ThreadPoolExecutor(max_workers=min(len(search_terms_batch), 4)) as executor:
                future_to_term = {
                    executor.submit(self.youtube_search_direct, term): term 
                    for term in search_terms_batch
                }
                
                for future in as_completed(future_to_term):
                    term = future_to_term[future]
                    try:
                        channels = future.result()
                        all_results[term] = channels
                        print(f"  🔍 '{term}': {len(channels)} channels found")
                    except Exception as e:
                        print(f"  ❌ Search error for '{term}': {e}")
                        all_results[term] = []
            
            return all_results
            
        except Exception as e:
            print(f"❌ Error in parallel searches: {e}")
            return {term: [] for term in search_terms_batch}
    
    def run_ultra_parallel_scraper(self, search_terms_file="extended_terms"):
        """Ultra-optimized scraper with maximum parallelization"""
        print("🚀 ULTRA-PARALLEL YOUTUBE SCRAPER - MAXIMUM PERFORMANCE")
        print("=" * 60)
        
        # Load search terms
        search_terms = self.load_search_terms_from_file(search_terms_file)
        
        if not search_terms:
            print("❌ No search terms to process.")
            return
        
        # Show initial stats
        stats = self.get_database_stats()
        memory_usage = self.get_memory_usage()
        print(f"📊 Database: {stats.get('total_channels', 0)} channels ({stats.get('database_size_mb', 0):.2f} MB)")
        print(f"🔄 Session: {self.session_id}")
        print(f"📝 Terms to process: {len(search_terms)}")
        print(f"🧠 Memory usage: {memory_usage:.1f}MB")
        print(f"⚡ Max workers: {self.max_workers}")
        print("=" * 60)
        
        try:
            # Process in larger batches for maximum efficiency
            search_batch_size = min(8, max(2, self.max_workers // 3))
            
            for batch_start in range(0, len(search_terms), search_batch_size):
                batch_end = min(batch_start + search_batch_size, len(search_terms))
                batch_terms = search_terms[batch_start:batch_end]
                
                print(f"\n🔥 ULTRA-BATCH {batch_start//search_batch_size + 1}: {len(batch_terms)} terms")
                
                # Step 1: Parallel search execution
                print("  🔍 Phase 1: Parallel search execution...")
                search_results = self.run_parallel_searches(batch_terms)
                
                # Step 2: Aggregate and filter channels
                print("  📊 Phase 2: Aggregating results...")
                all_channels_to_process = []
                
                for term, channels in search_results.items():
                    unprocessed = [url for url in channels if not self.is_url_processed(url)]
                    for url in unprocessed:
                        all_channels_to_process.append((url, term))
                    print(f"    '{term}': {len(channels)} found, {len(unprocessed)} new")
                
                if not all_channels_to_process:
                    print("  ✅ All channels already processed")
                    continue
                
                print(f"  🎯 Total new channels to validate: {len(all_channels_to_process)}")
                
                # Step 3: Ultra-parallel validation and saving
                print("  ⚡ Phase 3: Ultra-parallel validation...")
                
                batch_validated = 0
                batch_saved = 0
                
                # Process channels in optimal batches
                validation_batch_size = min(50, max(10, self.max_workers * 2))
                
                for val_start in range(0, len(all_channels_to_process), validation_batch_size):
                    val_end = min(val_start + validation_batch_size, len(all_channels_to_process))
                    val_batch = all_channels_to_process[val_start:val_end]
                    
                    # Group by search term for batch processing
                    term_groups = {}
                    for url, term in val_batch:
                        if term not in term_groups:
                            term_groups[term] = []
                        term_groups[term].append(url)
                    
                    # Parallel validation by term
                    with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                        validation_futures = []
                        
                        for term, urls in term_groups.items():
                            future = executor.submit(self.validate_channels_batch, urls, term, 20)
                            validation_futures.append(future)
                        
                        # Collect results
                        for future in as_completed(validation_futures):
                            try:
                                validated, saved = future.result()
                                batch_validated += validated
                                batch_saved += saved
                                
                                with self.lock:
                                    self.processed_count += validated
                                    self.saved_count += saved
                                    
                            except Exception as e:
                                print(f"    ⚠️ Validation batch error: {e}")
                
                # Progress update
                print(f"  ✅ Batch complete: {batch_validated} validated, {batch_saved} saved")
                print(f"  💾 Total progress: {self.processed_count} processed, {self.saved_count} saved")
                
                # Periodic maintenance
                self.periodic_save()
                
                # Memory management
                if batch_start % (search_batch_size * 2) == 0:
                    gc.collect()
                    memory_usage = self.get_memory_usage()
                    print(f"  🧠 Memory usage: {memory_usage:.1f}MB")
                    
                    if memory_usage > self.memory_limit_mb * 0.85:
                        print(f"  🧠 Memory cleanup: {memory_usage:.1f}MB")
                        if len(self.processed_urls) > 75000:
                            urls_list = list(self.processed_urls)
                            self.processed_urls = set(urls_list[-35000:])
                        gc.collect()
                
                # Delay between batches
                if batch_end < len(search_terms):
                    time.sleep(random.uniform(1.5, 3.0))
            
            self.mark_session_complete()
            
        except KeyboardInterrupt:
            print("\n\n⚠️ ULTRA-SCRAPER INTERRUPTED")
            self.save_resume_state()
            self.update_session_record()
            
        except Exception as e:
            print(f"\n❌ ULTRA-SCRAPER ERROR: {e}")
            self.save_resume_state()
            self.update_session_record()
        
        finally:
            final_stats = self.get_database_stats()
            print(f"\n🎉 ULTRA-PARALLEL SCRAPING COMPLETE")
            print("=" * 60)
            print(f"📊 Total channels: {final_stats.get('total_channels', 0)}")
            print(f"💾 Session stats: {self.processed_count} processed, {self.saved_count} saved")
            print(f"🗄️ Database size: {final_stats.get('database_size_mb', 0):.2f} MB")
            print(f"⚡ Max parallelization: {self.max_workers} workers")
            print("=" * 60)
    
    def run_resumable_scraper(self, search_terms_file="extended_terms"):
        """Main resumable scraper function with full multiprocessing"""
        print("🚀 ENHANCED RESUMABLE YOUTUBE SCRAPER - MULTIPROCESSING EDITION")
        print("=" * 60)
        
        # Load search terms with resume capability
        search_terms = self.load_search_terms_from_file(search_terms_file)
        
        if not search_terms:
            print("❌ No search terms to process. All terms may be completed or file not found.")
            return
        
        # Show initial stats
        stats = self.get_database_stats()
        memory_usage = self.get_memory_usage()
        print(f"📊 Database: {stats.get('total_channels', 0)} channels ({stats.get('database_size_mb', 0):.2f} MB)")
        print(f"🔄 Session: {self.session_id}")
        print(f"📝 Terms to process: {len(search_terms)}")
        print(f"🧠 Memory usage: {memory_usage:.1f}MB")
        print(f"⚡ Max workers: {self.max_workers}")
        print("=" * 60)
        
        try:
            # Determine batch size for parallel search processing
            search_batch_size = min(4, max(1, self.max_workers // 4))  # Conservative batching
            
            # Process search terms in batches with parallel validation
            for batch_start in range(0, len(search_terms), search_batch_size):
                batch_end = min(batch_start + search_batch_size, len(search_terms))
                batch_terms = search_terms[batch_start:batch_end]
                
                print(f"\n🔥 Processing batch {batch_start//search_batch_size + 1}: {len(batch_terms)} terms")
                
                # Process search terms in parallel
                batch_validated = 0
                batch_saved = 0
                
                if len(batch_terms) == 1:
                    # Single term - use all workers for channel validation
                    validated, saved = self.process_search_term_parallel(batch_terms[0])
                    batch_validated += validated
                    batch_saved += saved
                else:
                    # Multiple terms - parallel search processing
                    with ThreadPoolExecutor(max_workers=len(batch_terms)) as search_executor:
                        search_futures = {
                            search_executor.submit(self.process_search_term_parallel, term): term 
                            for term in batch_terms
                        }
                        
                        for future in as_completed(search_futures):
                            term = search_futures[future]
                            try:
                                validated, saved = future.result()
                                batch_validated += validated
                                batch_saved += saved
                            except Exception as e:
                                print(f"❌ Error processing batch term '{term}': {e}")
                
                # Progress update
                print(f"📊 Batch complete: {batch_validated} validated, {batch_saved} saved")
                print(f"💾 Total progress: {self.processed_count} processed, {self.saved_count} saved")
                
                # Periodic saves
                self.periodic_save()
                
                # Memory management
                if batch_start % (search_batch_size * 3) == 0:  # Every 3 batches
                    gc.collect()
                    memory_usage = self.get_memory_usage()
                    print(f"🧠 Memory usage: {memory_usage:.1f}MB")
                    
                    if memory_usage > self.memory_limit_mb * 0.8:
                        print(f"🧠 High memory usage: {memory_usage:.1f}MB - Running cleanup")
                        # Clear some processed URLs from memory
                        if len(self.processed_urls) > 50000:
                            urls_list = list(self.processed_urls)
                            self.processed_urls = set(urls_list[-25000:])  # Keep recent half
                        gc.collect()
                
                # Small delay between batches to avoid overwhelming servers
                if batch_end < len(search_terms):
                    time.sleep(random.uniform(2.0, 4.0))
            
            # Mark session as completed
            self.mark_session_complete()
            
        except KeyboardInterrupt:
            print("\n\n⚠️ SCRAPING INTERRUPTED BY USER")
            self.save_resume_state()
            self.update_session_record()
            
        except Exception as e:
            print(f"\n❌ UNEXPECTED ERROR: {e}")
            self.save_resume_state()
            self.update_session_record()
        
        finally:
            # Final stats and cleanup
            final_stats = self.get_database_stats()
            print(f"\n🎉 SCRAPING SESSION COMPLETE")
            print("=" * 60)
            print(f"📊 Total channels in database: {final_stats.get('total_channels', 0)}")
            print(f"💾 This session - Processed: {self.processed_count}, Saved: {self.saved_count}")
            print(f"🗄️ Database size: {final_stats.get('database_size_mb', 0):.2f} MB")
            print(f"🔄 Session ID: {self.session_id}")
            print(f"⚡ Multiprocessing workers used: {self.max_workers}")
            print("=" * 60)
            print("✅ State saved - You can resume anytime by running the script again!")

def main():
    """Main function with ultra-parallel processing"""
    print("🚀 ENHANCED RESUMABLE YOUTUBE CHANNEL SCRAPER")
    print("Features: Auto-resume, Progress tracking, Ultra-parallel processing")
    print("=" * 60)
    
    # Initialize scraper with optimized settings
    scraper = EnhancedResumableYouTubeScraper(
        max_workers=20,  # Increased for better parallelization
        memory_limit_mb=3072  # 3GB for better performance
    )
    
    # Run ultra-parallel scraper for maximum performance
    scraper.run_ultra_parallel_scraper("extended_terms")

if __name__ == "__main__":
    main()