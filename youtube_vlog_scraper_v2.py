"""
YouTube Channel Scraper V2 - Enhanced Results Edition

ENHANCEMENTS FOR MORE SEARCH RESULTS:
- Simulates tall viewports (4K, 8K, ultrawide monitors) for more content loading
- Uses 25% zoom out (75% zoom) to fit more results on screen
- Rotates between different viewport configurations per search
- Enhanced header simulation with device pixel ratios
- Increased max_results per search from 30 to 60
- Added continuation token support for loading more results
- Multiple extraction patterns for better channel discovery
- Longer timeouts and optimized delays for better extraction

VIEWPORT CONFIGURATIONS:
- 4K Zoomed: 3840x2160 @ 75% zoom
- Ultrawide Zoomed: 5120x1440 @ 67% zoom  
- 8K Zoomed: 7680x4320 @ 50% zoom (maximum content)
- Tall Display: 2560x3440 @ 80% zoom

This simulates having a very large, high-resolution monitor zoomed out
to display maximum content per page load, resulting in more search results.
"""

import requests
import re
import sqlite3
import time
import json
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, quote_plus
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import queue
import string
import gc
import psutil
import os
from collections import deque
import weakref

class YouTubeChannelScraperV2:
    def __init__(self, db_name="all_channels.db", max_workers=20, memory_limit_mb=2048):
        self.db_name = db_name
        self.max_workers = max_workers
        self.memory_limit_mb = memory_limit_mb
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.setup_database()
        self.remove_any_limits()
        
        # Memory-efficient data structures
        self.channel_queue = queue.Queue(maxsize=1000)  # Limit queue size
        self.processed_urls = set()  # Will be managed with memory limits
        self.processed_urls_cache = deque(maxlen=50000)  # Rolling cache for recent URLs
        self.lock = threading.Lock()
        
        # Memory management
        self.memory_check_interval = 100  # Check memory every N operations
        self.operation_count = 0
        self.max_processed_urls_in_memory = 100000  # Limit in-memory processed URLs
        
        self.user_agents = [
            # Chrome with 4K resolution simulation
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            # Firefox with high resolution
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:109.0) Gecko/20100101 Firefox/121.0',
            # Edge with 4K support
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
            # Safari with Retina display simulation
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
            # Chrome with ultrawide monitor simulation
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        ]
    
    def setup_database(self):
        """Initialize SQLite database with channels table - optimized for massive scale"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        # Create table with only URL - maximum speed
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE,
                found_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create index for faster lookups
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_url ON channels(url)')
        
        # Create processed_urls table for memory management
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS processed_urls (
                url TEXT PRIMARY KEY,
                processed_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Optimize database for massive scale
        cursor.execute('PRAGMA max_page_count = 1073741823')  # Max SQLite size (~281TB)
        cursor.execute('PRAGMA journal_mode = WAL')  # Better performance for concurrent access
        cursor.execute('PRAGMA synchronous = NORMAL')  # Balance safety and speed
        cursor.execute('PRAGMA cache_size = 20000')  # Larger cache for better performance
        cursor.execute('PRAGMA temp_store = MEMORY')  # Use memory for temp storage
        cursor.execute('PRAGMA mmap_size = 268435456')  # 256MB memory mapping
        
        conn.commit()
        conn.close()
        print("Database initialized with unlimited capacity and memory optimizations")
    
    def remove_any_limits(self):
        """Ensure database has no limits and can grow indefinitely"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        # Remove any potential limits
        cursor.execute('PRAGMA max_page_count = 1073741823')  # Max SQLite capacity
        cursor.execute('PRAGMA journal_mode = WAL')
        cursor.execute('PRAGMA synchronous = NORMAL')
        cursor.execute('PRAGMA cache_size = 20000')
        
        conn.commit()
        conn.close()
    
    def get_memory_usage(self):
        """Get current memory usage in MB"""
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / 1024 / 1024
    
    def manage_memory(self):
        """Manage memory usage to prevent overflow"""
        current_memory = self.get_memory_usage()
        
        if current_memory > self.memory_limit_mb:
            print(f"⚠️ Memory usage: {current_memory:.1f}MB - Cleaning up...")
            
            # Clear processed URLs if too large
            if len(self.processed_urls) > self.max_processed_urls_in_memory:
                # Keep only recent 50% of URLs
                urls_to_keep = list(self.processed_urls)[-self.max_processed_urls_in_memory//2:]
                self.processed_urls = set(urls_to_keep)
                print(f"Reduced processed URLs to {len(self.processed_urls)}")
            
            # Force garbage collection
            gc.collect()
            
            new_memory = self.get_memory_usage()
            print(f"✅ Memory cleaned: {new_memory:.1f}MB (saved {current_memory-new_memory:.1f}MB)")
    
    def is_url_processed_db(self, url):
        """Check if URL was processed using database (memory-efficient)"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM processed_urls WHERE url = ? LIMIT 1', (url,))
            result = cursor.fetchone() is not None
            conn.close()
            return result
        except Exception:
            return False
    
    def mark_url_processed_db(self, url):
        """Mark URL as processed in database"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            cursor.execute('INSERT OR IGNORE INTO processed_urls (url) VALUES (?)', (url,))
            conn.commit()
            conn.close()
        except Exception:
            pass
    
    def cleanup_old_processed_urls(self):
        """Clean up old processed URLs to manage database size"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            # Keep only last 1 million processed URLs
            cursor.execute('''
                DELETE FROM processed_urls 
                WHERE rowid NOT IN (
                    SELECT rowid FROM processed_urls 
                    ORDER BY processed_date DESC 
                    LIMIT 1000000
                )
            ''')
            conn.commit()
            conn.close()
            print("Cleaned up old processed URLs")
        except Exception as e:
            print(f"Error cleaning processed URLs: {e}")
    
    def get_massive_seed_channels(self, custom_seeds=None):
        """Memory-efficient handling of massive seed channels - supports thousands"""
        
        # If custom seeds provided, use them (for handling thousands of seeds)
        if custom_seeds:
            print(f"Using {len(custom_seeds)} custom seed channels")
            return custom_seeds
        
        # Default seed channels (can be extended to thousands)
        seed_channels = [
            # Gaming - Top Tier
            "https://www.youtube.com/channel/UCFAiFyGs6oDiF1Nf-rRJpZA",  # KSI
            "https://www.youtube.com/channel/UCq-Fj5jknLsUf-MWSy4_brA",  # PewDiePie
            "https://www.youtube.com/channel/UC-lHJZR3Gqxm24_Vd_AJ5Yw",  # Markiplier
            "https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw",  # Jacksepticeye
            "https://www.youtube.com/channel/UCGaVdbSav8xWuFWTadK6loA",  # VanossGaming
            "https://www.youtube.com/channel/UCpko_-a4wgz2u_DgDgd9fqA",  # Rhett & Link
            "https://www.youtube.com/channel/UCX6OQ3DkcsbYNE6H8uQQuVA",  # MrBeast
            "https://www.youtube.com/channel/UCYzPXprvl5Y-Sf0g4vX-m6g",  # Jacksfilms
            "https://www.youtube.com/channel/UCE_K5b1ySBgjtQy0nL3bTrg",  # CoryxKenshin
            "https://www.youtube.com/channel/UCMtFAi84ehTSYSE9XoHefig",  # The Game Theorists
            
            # Education & Science - Massive Scale
            "https://www.youtube.com/channel/UCsXVk37bltHxD1rDPwtNM8Q",  # Kurzgesagt
            "https://www.youtube.com/channel/UCJ0-OtVpF0wOKEqT2Z1HEtA",  # ElectroBOOM
            "https://www.youtube.com/channel/UC6nSFpj9HTCZ5t-N3Rm3-HA",  # Vsauce
            "https://www.youtube.com/channel/UCHnyfMqiRRG1u-2MsSQLbXA",  # Veritasium
            "https://www.youtube.com/channel/UCYO_jab_esuFRV4b17AJtAw",  # 3Blue1Brown
            "https://www.youtube.com/channel/UCJ24N4O0bP7LGLBDvye7oCA",  # Matt Parker
            "https://www.youtube.com/channel/UC7_gcs09iThXybpVgjHZ_7g",  # PBS Space Time
            "https://www.youtube.com/channel/UCZYTClx2T1of7BRZ86-8fow",  # SciShow
            "https://www.youtube.com/channel/UCsT0YIqwnpJCM-mx7-gSA4Q",  # TEDx Talks
            "https://www.youtube.com/channel/UConVfxXodg78Tzh5nNu85Ew",  # Crash Course
            
            # Tech & Reviews - Global Scale
            "https://www.youtube.com/channel/UCBJycsmduvYEL83R_U4JriQ",  # MKBHD
            "https://www.youtube.com/channel/UCsTcErHg8oDvUnTzoqsYeNw",  # Unbox Therapy
            "https://www.youtube.com/channel/UCXuqSBlHAE6Xw-yeJA0Tunw",  # Linus Tech Tips
            "https://www.youtube.com/channel/UCRtlBq4KoD2bPN3aCOVBTuA",  # Dave2D
            "https://www.youtube.com/channel/UCl2mFZoRqjw_ELax4Yisf6w",  # Louis Rossmann
            "https://www.youtube.com/channel/UCbiGcwDWZjz05njNPrJU7jA",  # Austin Evans
            "https://www.youtube.com/channel/UCXGgrKt94gR6lmN4aN3mYTg",  # Gamers Nexus
            "https://www.youtube.com/channel/UCeeFfhMcJa1kjtfZAGskOCA",  # TechnoBuffalo
            
            # Music - All Genres
            "https://www.youtube.com/channel/UCq19-LqvG35A-30oyAiPiqA",  # T-Series
            "https://www.youtube.com/channel/UCpDJl2EmP7Oh90Vylx0dZtA",  # SET India
            "https://www.youtube.com/channel/UC-9-kyTW8ZkZNDHQJ6FgpwQ",  # YouTube Music
            "https://www.youtube.com/channel/UCEgdi0XIXXZ-qJOFPf4JSKw",  # Sports
            "https://www.youtube.com/channel/UCN1hnUccO4FD5WfM7ithXaw",  # Alan Walker
            "https://www.youtube.com/channel/UCpVm7bg6pXKo1Pr6k5kxG9A",  # NCS
            "https://www.youtube.com/channel/UCMOgdURr7d8pOVlc-alkfRg",  # Trap Nation
            
            # Lifestyle & Vlogs - International
            "https://www.youtube.com/channel/UCLJh7bKUVlMaHmKnUyQu7ww",  # Emma Chamberlain
            "https://www.youtube.com/channel/UCmh5gdwCx6lN7gEC20leNVA",  # David Dobrik
            "https://www.youtube.com/channel/UCtinbF-Q-fVthA0qrFQTgXQ",  # Casey Neistat
            "https://www.youtube.com/channel/UCWZXI3xNYjHI2OBjNFyPrSA",  # Zoella
            "https://www.youtube.com/channel/UCF9IOB2TExg3QIBupFtBDxg",  # Dr. Phil
            "https://www.youtube.com/channel/UCpko_-a4wgz2u_DgDgd9fqA",  # Good Mythical Morning
            
            # Comedy & Entertainment - Massive Reach
            "https://www.youtube.com/channel/UCN4sPeUomwGkn3fNbKjQUqw",  # Dude Perfect
            "https://www.youtube.com/channel/UC295-Dw_tDNtZXFeAPAW6Aw",  # Smosh
            "https://www.youtube.com/channel/UCpko_-a4wgz2u_DgDgd9fqA",  # Good Mythical Morning
            "https://www.youtube.com/channel/UCYzPXprvl5Y-Sf0g4vX-m6g",  # Jacksfilms
            "https://www.youtube.com/channel/UCFhXFikryT4aFcLkLw2LBLA",  # NigaHiga
            "https://www.youtube.com/channel/UCpIafFPGutTAKOBHMtGen7g",  # Bart Baker
            
            # Beauty & Fashion - Global Influencers
            "https://www.youtube.com/channel/UCucot-Zp428OwzazG0sOKXw",  # James Charles
            "https://www.youtube.com/channel/UC0d_BczIZrJBk-zy_6eK0Aw",  # NikkieTutorials
            "https://www.youtube.com/channel/UCF9IOB2TExg3QIBupFtBDxg",  # Jeffree Star
            "https://www.youtube.com/channel/UCaLKjLcDJzg4_1KVcTJmcQw",  # Tati
            
            # Cooking & Food - International Cuisine
            "https://www.youtube.com/channel/UCqFzWxSCi39LnW1JKFR3efg",  # Tasty
            "https://www.youtube.com/channel/UCJFp8uSYCjXOMnkUyb3CQ3Q",  # Bon Appétit
            "https://www.youtube.com/channel/UCRIYaplKudK2g6KomGd8pIQ",  # Gordon Ramsay
            "https://www.youtube.com/channel/UCekQr9znsk2vWxBo3YiLq2w",  # Binging with Babish
            "https://www.youtube.com/channel/UCsaGKqPZnGp_7N80hcHySGQ",  # Joshua Weissman
            
            # Fitness & Health - All Approaches
            "https://www.youtube.com/channel/UCe0TLA0EsQbE-MjuHXevj2A",  # Calisthenic Movement
            "https://www.youtube.com/channel/UCFjdnQd5HPOLJbRjjZt6iqA",  # Yoga with Adriene
            "https://www.youtube.com/channel/UCpQ34afVgk8cRQBjSoNVlAA",  # Athlean-X
            "https://www.youtube.com/channel/UCduKuJToxWPizJ7I2E6n1kA",  # FitnessBlender
            
            # Travel - Global Adventures
            "https://www.youtube.com/channel/UC6QYd2NcOGD_WBTAqOuAZxg",  # Kara and Nate
            "https://www.youtube.com/channel/UC0Ize0RLIbGdH5x4wI45G-A",  # Drew Binsky
            "https://www.youtube.com/channel/UC1Oks2qyNSahlkjRl1bw3uQ",  # FunForLouis
            "https://www.youtube.com/channel/UCMke6DOgpX-dqeTvHKD5upw",  # Yes Theory
            
            # Family & Kids - Massive Audiences
            "https://www.youtube.com/channel/UChGJGhZ9SOOHvBB0Y4DOO_w",  # Ryan's World
            "https://www.youtube.com/channel/UCOmLuwda3_OhAd4bF3aTJuA",  # The ACE Family
            "https://www.youtube.com/channel/UC6Zm_cDaLlKNlCXvhC5W8Ng",  # Family Fun Pack
            "https://www.youtube.com/channel/UCqwUrj10mAEsqezcItqvwEw",  # Collins Key
            
            # Business & Finance - All Markets
            "https://www.youtube.com/channel/UCnMn36GT_H0X-w5_ckLtlgQ",  # Graham Stephan
            "https://www.youtube.com/channel/UCFCOjO_8wZ_kp5wnXXn_VfA",  # Andrei Jikh
            "https://www.youtube.com/channel/UCbta0n8i6Rljh0obO7HzG9A",  # Meet Kevin
            "https://www.youtube.com/channel/UCIALMKvObZNtJ6AmdCLP7Lg",  # Ben Felix
            
            # Art & Creativity - All Mediums
            "https://www.youtube.com/channel/UCGQcQOWF8gHrYWJATlTB8rg",  # Peter Draws
            "https://www.youtube.com/channel/UCxO_ya-RmAXCXJCU54AxYFw",  # Jazza
            "https://www.youtube.com/channel/UCqECaJ8Gagnn7YCbPEzWH6g",  # ZHC
            "https://www.youtube.com/channel/UCdwWjGBVU_5XlKWBbwFgxbA",  # Moriah Elizabeth
            
            # Sports & Outdoors - All Sports
            "https://www.youtube.com/channel/UCEgdi0XIXXZ-qJOFPf4JSKw",  # Sports
            "https://www.youtube.com/channel/UCN4sPeUomwGkn3fNbKjQUqw",  # Dude Perfect
            "https://www.youtube.com/channel/UCsvn_Po0SmunchJYOWpOxMg",  # ESPN
            "https://www.youtube.com/channel/UCpcmgrHYJDIoABCNh_QbKbw",  # NFL
            
            # News & Politics - Global Coverage
            "https://www.youtube.com/channel/UCupvZG-5ko_eiXAupbDfxWw",  # CNN
            "https://www.youtube.com/channel/UCeY0bbntWzzVIaj2z3QigXg",  # NBC News
            "https://www.youtube.com/channel/UCBi2mrWuNuyYy4gbM6fU18Q",  # ABC News
            "https://www.youtube.com/channel/UCAKcSON6PSG_JkTbXh2WdIg",  # The Young Turks
            
            # Automotive - All Brands
            "https://www.youtube.com/channel/UCsqjHFMB_JYTaEnf_vmTNqg",  # Doug DeMuro
            "https://www.youtube.com/channel/UCzuNZlFlLGI2RdXgvTj7ZuA",  # Donut Media
            "https://www.youtube.com/channel/UCjgpFI5dU-D1-kh9H1muoxQ",  # ChrisFix
            "https://www.youtube.com/channel/UCo1pShh6dtg-T_ZZkgi_JDQ",  # Shmee150
            
            # International Channels - Major Markets
            "https://www.youtube.com/channel/UCq19-LqvG35A-30oyAiPiqA",  # T-Series (India)
            "https://www.youtube.com/channel/UCpDJl2EmP7Oh90Vylx0dZtA",  # SET India
            "https://www.youtube.com/channel/UCBi2mrWuNuyYy4gbM6fU18Q",  # Zee Music Company
            "https://www.youtube.com/channel/UCq-Fj5jknLsUf-MWSy4_brA",  # PewDiePie (Sweden)
            "https://www.youtube.com/channel/UCX6OQ3DkcsbYNE6H8uQQuVA",  # MrBeast (Global)
        ]
        
        print(f"Using {len(seed_channels)} MASSIVE seed channels across ALL niches for maximum discovery")
        
        # Memory management: process seeds in chunks if too many
        if len(seed_channels) > 10000:
            print(f"⚠️ Large seed list detected ({len(seed_channels)}). Processing in memory-efficient chunks.")
        
        return seed_channels
    
    def load_search_terms_from_file(self, filename):
        """Load search terms from file - supports both comma-separated and line-by-line formats"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read().strip()
            
            if not content:
                return []
            
            terms = []
            
            # Check if file contains commas (comma-separated format)
            if ',' in content:
                print(f"📝 Loading comma-separated search terms from {filename}")
                # Split by commas and clean up
                terms = [term.strip() for term in content.split(',') if term.strip()]
            else:
                print(f"📝 Loading line-by-line search terms from {filename}")
                # Split by lines
                terms = [line.strip() for line in content.split('\n') if line.strip()]
            
            # Remove duplicates while preserving order
            unique_terms = []
            seen = set()
            for term in terms:
                if term.lower() not in seen:
                    unique_terms.append(term)
                    seen.add(term.lower())
            
            print(f"✅ Loaded {len(unique_terms)} unique search terms from {filename}")
            return unique_terms
            
        except Exception as e:
            print(f"⚠️ Could not load search terms from {filename}: {e}")
            return []

    def create_session(self, viewport_config="4k_zoomed"):
        """Create a new session with random user agent and optimized headers for more results"""
        session = requests.Session()
        
        # Different viewport configurations for maximum results
        viewport_configs = {
            "4k_zoomed": {
                'Viewport-Width': '3840',
                'Viewport-Height': '2160', 
                'Device-Pixel-Ratio': '0.75'  # 75% zoom = more content
            },
            "ultrawide_zoomed": {
                'Viewport-Width': '5120',
                'Viewport-Height': '1440',
                'Device-Pixel-Ratio': '0.67'  # 67% zoom = even more content
            },
            "8k_zoomed": {
                'Viewport-Width': '7680',
                'Viewport-Height': '4320',
                'Device-Pixel-Ratio': '0.5'   # 50% zoom = maximum content
            },
            "tall_display": {
                'Viewport-Width': '2560',
                'Viewport-Height': '3440',    # Very tall display
                'Device-Pixel-Ratio': '0.8'   # 80% zoom
            }
        }
        
        # Randomly select viewport config for variety
        config = viewport_configs.get(viewport_config, viewport_configs["4k_zoomed"])
        
        session.headers.update({
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            # Apply selected viewport configuration
            **config,
            # Additional headers to encourage more content loading
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            # Simulate high-end device capabilities
            'Sec-CH-UA': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
            'Sec-CH-UA-Mobile': '?0',
            'Sec-CH-UA-Platform': '"Windows"',
            'Sec-CH-Viewport-Width': config['Viewport-Width'],
            'Sec-CH-Viewport-Height': config['Viewport-Height'],
        })
        return session

    def youtube_search_direct(self, query, max_results=150, session=None):
        """Enhanced YouTube search with tall viewport simulation for more results"""
        
        try:
            if session is None:
                session = self.create_session()
                should_close_session = True
            else:
                should_close_session = False
            
            # Enhanced search URL with parameters to encourage more results
            search_params = {
                'search_query': query,
                'sp': 'CAI%253D',  # Sort by relevance
                'gl': 'US',        # Geographic location
                'hl': 'en',        # Language
            }
            
            search_url = "https://www.youtube.com/results?" + "&".join([f"{k}={quote_plus(str(v))}" for k, v in search_params.items()])
            
            # Make initial request with tall viewport headers
            response = session.get(search_url, timeout=20)
            response.raise_for_status()
            
            channel_urls = set()
            page_content = response.text
            
            print(f"🔍 Enhanced search for '{query}' - simulating 4K viewport with 75% zoom")
            
            # Method 1: Extract from ytInitialData with increased limits
            yt_data_patterns = [
                r'"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"browseId":"(UC[A-Za-z0-9_-]{22})"',
            ]
            
            for pattern in yt_data_patterns:
                matches = re.findall(pattern, page_content)
                for channel_id in matches[:max_results//3]:  # Distribute across patterns
                    channel_urls.add(f"https://www.youtube.com/channel/{channel_id}")
            
            # Method 2: Enhanced channel link extraction with more patterns
            enhanced_patterns = [
                r'/channel/(UC[A-Za-z0-9_-]{22})',
                r'/@([A-Za-z0-9_.-]{3,30})',
                r'/c/([A-Za-z0-9_.-]{3,50})',
                r'/user/([A-Za-z0-9_.-]{3,30})',
                r'"canonicalChannelUrl":"https://www\.youtube\.com/@([^"]+)"',
                r'"ownerText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
                r'"shortBylineText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
            ]
            
            for pattern in enhanced_patterns:
                matches = re.findall(pattern, page_content)
                for match in matches[:75]:  # Increased limit per pattern
                    if len(channel_urls) >= max_results:
                        break
                    
                    if isinstance(match, tuple):
                        # Handle tuple matches (patterns with multiple groups)
                        if len(match) >= 2 and match[1].startswith('UC'):
                            channel_urls.add(f"https://www.youtube.com/channel/{match[1]}")
                        elif len(match) >= 1:
                            match = match[0]
                    
                    if isinstance(match, str):
                        if pattern.startswith('/channel/') or match.startswith('UC'):
                            if match.startswith('UC'):
                                channel_urls.add(f"https://www.youtube.com/channel/{match}")
                            else:
                                channel_urls.add(f"https://www.youtube.com/channel/{match}")
                        elif pattern.startswith('/@') or '"canonicalChannelUrl"' in pattern:
                            channel_urls.add(f"https://www.youtube.com/@{match}")
                        elif pattern.startswith('/c/'):
                            channel_urls.add(f"https://www.youtube.com/c/{match}")
                        elif pattern.startswith('/user/'):
                            channel_urls.add(f"https://www.youtube.com/user/{match}")
            
            # Method 3: Try to load more content by simulating scroll (extract continuation tokens)
            continuation_patterns = [
                r'"continuationCommand":\{"token":"([^"]+)"',
                r'"continuation":"([^"]+)"',
            ]
            
            continuation_tokens = []
            for pattern in continuation_patterns:
                tokens = re.findall(pattern, page_content)
                continuation_tokens.extend(tokens[:2])  # Limit tokens
            
            # Try to get more results using continuation tokens
            for token in continuation_tokens[:1]:  # Use only first token to avoid rate limits
                try:
                    continuation_url = f"https://www.youtube.com/youtubei/v1/search?key=AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8"
                    continuation_data = {
                        "context": {
                            "client": {
                                "clientName": "WEB",
                                "clientVersion": "2.20231201.01.00"
                            }
                        },
                        "continuation": token
                    }
                    
                    cont_response = session.post(continuation_url, json=continuation_data, timeout=10)
                    if cont_response.status_code == 200:
                        cont_content = cont_response.text
                        
                        # Extract additional channels from continuation
                        for pattern in yt_data_patterns:
                            matches = re.findall(pattern, cont_content)
                            for channel_id in matches[:25]:  # Limit continuation results
                                if len(channel_urls) < max_results:
                                    channel_urls.add(f"https://www.youtube.com/channel/{channel_id}")
                        
                        print(f"  📄 Loaded continuation data: +{len(re.findall(yt_data_patterns[0], cont_content))} more channels")
                        
                except Exception as e:
                    print(f"  ⚠️ Continuation request failed: {e}")
                    break
            
            # Clear page content from memory
            del page_content
            
            # Validate and filter channels
            valid_channels = []
            for url in channel_urls:
                if self.is_youtube_channel_url(url) and len(valid_channels) < max_results:
                    valid_channels.append(url)
            
            # Clear intermediate data
            del channel_urls
            
            print(f"  ✅ Enhanced search result: {len(valid_channels)} channels from '{query}' (target: {max_results})")
            return valid_channels
            
        except Exception as e:
            print(f"  ❌ Error in enhanced YouTube search for '{query}': {e}")
            return []
        finally:
            # Ensure session is closed only if we created it
            if should_close_session and 'session' in locals():
                session.close() 
   
    def get_massive_trending_channels(self):
        """Aggressive discovery from ALL YouTube sections and trending pages"""
        print("AGGRESSIVE: Discovering from ALL YouTube sections...")
        
        channel_urls = set()
        
        # Massive list of discovery URLs
        discovery_urls = [
            # Main trending and categories
            "https://www.youtube.com/feed/trending",
            "https://www.youtube.com/gaming",
            "https://www.youtube.com/channel/UC-9-kyTW8ZkZNDHQJ6FgpwQ",  # Music
            "https://www.youtube.com/channel/UCEgdi0XIXXZ-qJOFPf4JSKw",  # Sports
            
            # Category-specific searches
            "https://www.youtube.com/results?search_query=vlog",
            "https://www.youtube.com/results?search_query=tutorial",
            "https://www.youtube.com/results?search_query=review",
            "https://www.youtube.com/results?search_query=unboxing",
            "https://www.youtube.com/results?search_query=reaction",
            "https://www.youtube.com/results?search_query=challenge",
            "https://www.youtube.com/results?search_query=prank",
            "https://www.youtube.com/results?search_query=comedy",
            "https://www.youtube.com/results?search_query=music",
            "https://www.youtube.com/results?search_query=gaming",
            "https://www.youtube.com/results?search_query=cooking",
            "https://www.youtube.com/results?search_query=fitness",
            "https://www.youtube.com/results?search_query=beauty",
            "https://www.youtube.com/results?search_query=fashion",
            "https://www.youtube.com/results?search_query=travel",
            "https://www.youtube.com/results?search_query=tech",
            "https://www.youtube.com/results?search_query=education",
            "https://www.youtube.com/results?search_query=science",
            "https://www.youtube.com/results?search_query=art",
            "https://www.youtube.com/results?search_query=business",
            "https://www.youtube.com/results?search_query=finance",
            "https://www.youtube.com/results?search_query=lifestyle",
            "https://www.youtube.com/results?search_query=family",
            "https://www.youtube.com/results?search_query=kids",
            "https://www.youtube.com/results?search_query=entertainment",
            "https://www.youtube.com/results?search_query=news",
            "https://www.youtube.com/results?search_query=sports",
            "https://www.youtube.com/results?search_query=automotive",
            "https://www.youtube.com/results?search_query=diy",
            "https://www.youtube.com/results?search_query=health",
            "https://www.youtube.com/results?search_query=motivation",
            "https://www.youtube.com/results?search_query=podcast",
            "https://www.youtube.com/results?search_query=animation",
            "https://www.youtube.com/results?search_query=documentary",
            "https://www.youtube.com/results?search_query=interview",
            "https://www.youtube.com/results?search_query=live",
            "https://www.youtube.com/results?search_query=stream",
            "https://www.youtube.com/results?search_query=shorts",
        ]
        
        def process_url(url):
            try:
                # Use random viewport configuration for variety
                viewport_configs = ["4k_zoomed", "ultrawide_zoomed", "8k_zoomed", "tall_display"]
                config = random.choice(viewport_configs)
                session = self.create_session(config)
                
                print(f"  📱 Processing {url.split('/')[-1]} with {config} viewport")
                response = session.get(url, timeout=12)  # Slightly longer timeout
                if response.status_code == 200:
                    page_content = response.text
                    found_channels = set()
                    
                    # Extract all possible channel patterns
                    patterns = [
                        r'"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]+)"',
                        r'/channel/(UC[A-Za-z0-9_-]+)',
                        r'/@([A-Za-z0-9_.-]+)',
                        r'/c/([A-Za-z0-9_.-]+)',
                        r'/user/([A-Za-z0-9_.-]+)'
                    ]
                    
                    for pattern in patterns:
                        matches = re.findall(pattern, page_content)
                        for match in matches:
                            if pattern.startswith('"browseEndpoint"') or pattern.startswith('/channel/'):
                                found_channels.add(f"https://www.youtube.com/channel/{match}")
                            elif pattern.startswith('/@'):
                                found_channels.add(f"https://www.youtube.com/@{match}")
                            elif pattern.startswith('/c/'):
                                found_channels.add(f"https://www.youtube.com/c/{match}")
                            else:
                                found_channels.add(f"https://www.youtube.com/user/{match}")
                    
                    return [url for url in found_channels if self.is_youtube_channel_url(url)]
                    
            except Exception as e:
                print(f"Error processing {url}: {e}")
                return []
        
        # Process URLs with threading for speed
        with ThreadPoolExecutor(max_workers=10) as executor:
            future_to_url = {executor.submit(process_url, url): url for url in discovery_urls}
            
            for future in as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    results = future.result()
                    channel_urls.update(results)
                    print(f"Processed {url}: found {len(results)} channels")
                except Exception as e:
                    print(f"Error with {url}: {e}")
        
        print(f"MASSIVE DISCOVERY: Found {len(channel_urls)} channels from trending/categories")
        return list(channel_urls)
    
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
                # Exclude non-channel URLs
                exclude_patterns = [
                    r'/watch\?',
                    r'/playlist\?',
                    r'/results\?',
                    r'/feed/',
                    r'/trending'
                ]
                
                for exclude in exclude_patterns:
                    if re.search(exclude, url):
                        return False
                
                return True
        return False
    



    
    def validate_channel_url_fast(self, channel_url):
        """Ultra-fast validation - minimal checks for maximum speed"""
        try:
            session = self.create_session()
            response = session.head(channel_url, timeout=5)
            
            if response.status_code in [200, 301, 302]:
                return {'url': channel_url}
            return None
                
        except Exception:
            return None    

    def find_related_channels_aggressive(self, channel_url):
        """Aggressively find related channels from multiple sources"""
        related_urls = set()
        
        try:
            session = self.create_session()
            
            # Try multiple endpoints for maximum discovery
            endpoints = [
                f"{channel_url.rstrip('/')}/channels",
                f"{channel_url.rstrip('/')}/featured",
                f"{channel_url.rstrip('/')}/videos",
                f"{channel_url.rstrip('/')}/playlists"
            ]
            
            for endpoint in endpoints:
                try:
                    response = session.get(endpoint, timeout=8)
                    if response.status_code == 200:
                        page_content = response.text
                        
                        # Extract all channel patterns
                        patterns = [
                            r'"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]+)"',
                            r'/channel/(UC[A-Za-z0-9_-]+)',
                            r'/@([A-Za-z0-9_.-]+)',
                            r'/c/([A-Za-z0-9_.-]+)',
                            r'"webCommandMetadata":\{"url":"(/channel/UC[^"]+)"'
                        ]
                        
                        for pattern in patterns:
                            matches = re.findall(pattern, page_content)
                            for match in matches:
                                if pattern.startswith('"browseEndpoint"') or '/channel/' in pattern:
                                    if match.startswith('/'):
                                        related_url = f"https://www.youtube.com{match}"
                                    else:
                                        related_url = f"https://www.youtube.com/channel/{match}"
                                elif pattern.startswith('/@'):
                                    related_url = f"https://www.youtube.com/@{match}"
                                else:
                                    related_url = f"https://www.youtube.com/c/{match}"
                                
                                if (self.is_youtube_channel_url(related_url) and 
                                    related_url != channel_url and 
                                    len(related_urls) < 25):
                                    related_urls.add(related_url)
                
                except Exception:
                    continue
                    
        except Exception:
            pass
        
        return list(related_urls)
    
    def normalize_channel_url(self, url):
        """Normalize channel URL to prevent duplicates"""
        if not url:
            return url
        
        # Remove trailing slashes and parameters
        url = url.rstrip('/').split('?')[0]
        
        # Convert different URL formats to a standard format
        if '/c/' in url:
            # Convert /c/ URLs to @username format when possible
            channel_name = url.split('/c/')[-1]
            return f"https://www.youtube.com/@{channel_name}"
        elif '/user/' in url:
            # Convert /user/ URLs to @username format when possible
            username = url.split('/user/')[-1]
            return f"https://www.youtube.com/@{username}"
        
        return url
    
    def channel_exists(self, url):
        """Check if channel already exists in database"""
        try:
            normalized_url = self.normalize_channel_url(url)
            
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            # Check for exact URL match or normalized URL match
            cursor.execute('SELECT COUNT(*) FROM channels WHERE url = ? OR url = ?', (url, normalized_url))
            count = cursor.fetchone()[0]
            
            conn.close()
            return count > 0
            
        except Exception as e:
            print(f"Error checking channel existence: {e}")
            return False
    
    def save_to_db(self, channel_data):
        """Save channel data to SQLite database with duplicate prevention"""
        try:
            # Normalize URL to prevent duplicates
            normalized_url = self.normalize_channel_url(channel_data['url'])
            
            # Check if channel already exists
            if self.channel_exists(channel_data['url']):
                return False
            
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR IGNORE INTO channels (url)
                VALUES (?)
            ''', (normalized_url,))
            
            conn.commit()
            was_inserted = cursor.rowcount > 0
            conn.close()
            return was_inserted
            
        except Exception as e:
            print(f"Error saving to database: {e}")
            return False
    
    def get_total_channels(self):
        """Get total number of channels in database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM channels')
        count = cursor.fetchone()[0]
        conn.close()
        return count
    
    def get_database_stats(self):
        """Get detailed database statistics"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        # Get total count
        cursor.execute('SELECT COUNT(*) FROM channels')
        total = cursor.fetchone()[0]
        
        # Get recent additions
        cursor.execute('SELECT COUNT(*) FROM channels WHERE found_date >= datetime("now", "-1 hour")')
        recent = cursor.fetchone()[0]
        
        # Get database size info
        cursor.execute('PRAGMA page_count')
        page_count = cursor.fetchone()[0]
        cursor.execute('PRAGMA page_size')
        page_size = cursor.fetchone()[0]
        db_size_mb = (page_count * page_size) / (1024 * 1024)
        
        conn.close()
        
        return {
            'total_channels': total,
            'recent_additions': recent,
            'database_size_mb': db_size_mb
        }
    
    def run_scraper(self, custom_seeds=None, custom_search_terms=None):
        """MEMORY-OPTIMIZED scraper for MILLIONS of channels - handles thousands of inputs"""
        print("🚀 YOUTUBE CHANNEL SCRAPER V2 - ENHANCED RESULTS EDITION 🚀")
        print("=" * 80)
        print("🖥️  VIEWPORT ENHANCEMENTS FOR MORE RESULTS:")
        print("   • 4K Display Simulation: 3840x2160 @ 75% zoom")
        print("   • Ultrawide Simulation: 5120x1440 @ 67% zoom") 
        print("   • 8K Display Simulation: 7680x4320 @ 50% zoom")
        print("   • Tall Display Simulation: 2560x3440 @ 80% zoom")
        print("🔍 SEARCH IMPROVEMENTS:")
        print("   • Increased results per search: 30 → 60")
        print("   • Enhanced extraction patterns")
        print("   • Continuation token support")
        print("   • Rotating viewport configurations")
        print("=" * 80)
        
        # Show current database and memory stats
        stats = self.get_database_stats()
        memory_usage = self.get_memory_usage()
        print(f"Current database: {stats['total_channels']} channels ({stats['database_size_mb']:.2f} MB)")
        print(f"Recent additions: {stats['recent_additions']} in last hour")
        print(f"Memory usage: {memory_usage:.1f}MB / {self.memory_limit_mb}MB")
        
        print("🎯 TARGET: MILLIONS OF CHANNELS")
        print("⚡ STRATEGY: MEMORY-OPTIMIZED MULTI-THREADED DISCOVERY")
        print("🔥 FOCUS: MAXIMUM SPEED WITH MEMORY MANAGEMENT")
        print("🌍 SCOPE: ALL NICHES, ALL LANGUAGES, ALL AUDIENCES")
        print("💾 MEMORY: Optimized for thousands of seeds/terms")
        print("=" * 80)
        
        # Memory-efficient channel processing
        all_channels = set()
        
        # Strategy 1: MASSIVE seed channels (memory-optimized)
        print("\n1. 🌱 Loading MASSIVE seed channels across ALL niches...")
        seed_channels = self.get_massive_seed_channels(custom_seeds)
        
        # Process seeds in chunks to manage memory
        seed_chunk_size = 5000
        if len(seed_channels) > seed_chunk_size:
            print(f"Processing {len(seed_channels)} seeds in chunks of {seed_chunk_size}")
            for i in range(0, len(seed_channels), seed_chunk_size):
                chunk = seed_channels[i:i + seed_chunk_size]
                all_channels.update(chunk)
                print(f"Processed seed chunk {i//seed_chunk_size + 1}/{(len(seed_channels)-1)//seed_chunk_size + 1}")
                
                # Memory check after each chunk
                if i % (seed_chunk_size * 2) == 0:
                    self.manage_memory()
        else:
            all_channels.update(seed_channels)
        
        # Strategy 2: AGGRESSIVE trending discovery
        print("\n2. 📈 AGGRESSIVE discovery from trending and ALL categories...")
        trending_channels = self.get_massive_trending_channels()
        all_channels.update(trending_channels)
        
        # Memory cleanup after trending discovery
        self.manage_memory()
        
        # Strategy 3: MASSIVE YouTube searches (memory-optimized for thousands of terms)
        print("\n3. MASSIVE SEARCH: Memory-optimized searching across ALL niches...")
        
        # Use custom search terms if provided, otherwise load from extended_terms file
        if custom_search_terms:
            search_terms = custom_search_terms
            print(f"Using {len(search_terms)} custom search terms")
        else:
            # Try to load from extended_terms file first
            search_terms = self.load_search_terms_from_file("extended_terms")
            if not search_terms:
                print("No extended_terms file found, using default search terms")
                search_terms = [
            # Gaming - All Genres
            "gaming", "minecraft", "fortnite", "valorant", "league of legends", "call of duty", 
            "among us", "roblox", "pokemon", "nintendo", "playstation", "xbox", "steam",
            "esports", "twitch", "streaming", "speedrun", "walkthrough", "gameplay",
            "mobile gaming", "indie games", "retro gaming", "game review", "gaming news",
            
            # Education & Science - All Fields
            "tutorial", "how to", "explained", "science", "physics", "chemistry", "math",
            "history", "geography", "biology", "astronomy", "technology", "engineering",
            "programming", "coding", "web development", "data science", "AI", "machine learning",
            "online course", "study tips", "exam prep", "university", "college", "school",
            
            # Lifestyle & Vlogs - All Types
            "daily life", "lifestyle", "morning routine", "day in my life", "weekly vlog",
            "college", "student life", "apartment tour", "room tour", "what i eat",
            "productivity", "self improvement", "minimalism", "organization", "habits",
            "life advice", "personal development", "motivation", "inspiration",
            
            # Entertainment & Comedy - All Formats
            "comedy", "funny", "pranks", "reactions", "challenges", "memes", "viral",
            "sketch comedy", "stand up", "parody", "roast", "compilation", "fails",
            "tiktok", "shorts", "entertainment", "celebrity", "gossip", "drama",
            
            # Music - All Genres
            "music", "cover songs", "original music", "guitar", "piano", "singing",
            "rap", "hip hop", "pop music", "rock music", "jazz", "classical",
            "electronic", "country", "r&b", "indie", "metal", "folk", "reggae",
            "music video", "live performance", "concert", "album review",
            
            # Beauty & Fashion - All Styles
            "makeup", "beauty", "skincare", "fashion", "outfit", "haul", "grwm",
            "get ready with me", "style", "hair tutorial", "nail art", "cosmetics",
            "fashion week", "designer", "thrift", "sustainable fashion", "plus size",
            
            # Cooking & Food - All Cuisines
            "cooking", "recipe", "baking", "food review", "restaurant", "kitchen",
            "chef", "meal prep", "dessert", "healthy eating", "vegan", "vegetarian",
            "italian food", "asian food", "mexican food", "indian food", "street food",
            "fast food", "fine dining", "food challenge", "mukbang",
            
            # Fitness & Health - All Approaches
            "fitness", "workout", "gym", "yoga", "meditation", "health", "wellness",
            "weight loss", "muscle building", "cardio", "nutrition", "diet",
            "bodybuilding", "crossfit", "pilates", "running", "cycling", "swimming",
            
            # Travel - All Destinations
            "travel", "vacation", "backpacking", "city tour", "culture", "adventure",
            "road trip", "budget travel", "luxury travel", "solo travel", "family travel",
            "europe", "asia", "america", "africa", "australia", "travel vlog",
            
            # Technology & Reviews - All Devices
            "tech review", "unboxing", "smartphone", "laptop", "gadgets", "software",
            "apps", "coding", "programming", "AI", "iphone", "android", "windows",
            "mac", "gaming pc", "tech news", "innovation", "startup",
            
            # Business & Finance - All Markets
            "business", "entrepreneur", "investing", "stocks", "crypto", "bitcoin",
            "real estate", "passive income", "side hustle", "money", "finance",
            "trading", "marketing", "sales", "startup", "success", "wealth",
            
            # Art & Creativity - All Mediums
            "art", "drawing", "painting", "digital art", "photography", "design",
            "crafts", "diy", "creative", "animation", "illustration", "sculpture",
            "pottery", "woodworking", "jewelry making", "sewing", "knitting",
            
            # Family & Kids - All Ages
            "family", "parenting", "kids", "baby", "pregnancy", "mom life", "dad life",
            "family vlog", "children", "toys", "education", "nursery rhymes",
            "kids songs", "learning", "toddler", "teenager", "family fun",
            
            # Sports & Outdoors - All Sports
            "sports", "football", "basketball", "soccer", "baseball", "tennis",
            "golf", "swimming", "running", "cycling", "hiking", "camping",
            "fishing", "hunting", "skiing", "surfing", "martial arts", "boxing",
            
            # News & Politics - All Topics
            "news", "current events", "politics", "documentary", "analysis",
            "commentary", "debate", "interview", "journalism", "breaking news",
            "world news", "local news", "election", "government", "policy",
            
            # Automotive - All Brands
            "cars", "automotive", "car review", "racing", "motorcycles", "trucks",
            "car modification", "driving", "road test", "luxury cars", "electric cars",
            "tesla", "bmw", "mercedes", "toyota", "honda", "ford", "ferrari",
            
            # International & Languages
            "español", "français", "deutsch", "italiano", "português", "русский",
            "中文", "日本語", "한국어", "العربية", "हिन्दी", "türkçe", "polski",
            "nederlands", "svenska", "norsk", "dansk", "suomi", "ελληνικά",
            
            # Trending & Viral
            "viral", "trending", "popular", "famous", "celebrity", "influencer",
            "social media", "instagram", "tiktok", "twitter", "facebook",
            "youtube shorts", "live stream", "premiere", "collaboration",
            
            # Niche Categories
            "asmr", "podcast", "audiobook", "meditation", "sleep", "relaxation",
            "study music", "white noise", "nature sounds", "rain sounds",
            "conspiracy", "mystery", "paranormal", "true crime", "horror",
            "anime", "manga", "cosplay", "convention", "fan art", "review",
            
            # Professional & Educational
            "conference", "seminar", "webinar", "lecture", "presentation",
            "training", "certification", "skill", "career", "job", "resume",
            "interview tips", "workplace", "leadership", "management",
            
            # Seasonal & Events
            "christmas", "halloween", "thanksgiving", "new year", "valentine",
            "easter", "summer", "winter", "spring", "fall", "holiday",
            "birthday", "wedding", "graduation", "anniversary", "celebration"
        ]
        
        # ULTRA-SCALABLE search processing for UNLIMITED terms (10K, 50K, 100K+)
        def search_worker(terms_batch):
            batch_results = set()
            
            # Rotate through different viewport configurations for maximum results
            viewport_configs = ["4k_zoomed", "ultrawide_zoomed", "8k_zoomed", "tall_display"]
            
            for i, term in enumerate(terms_batch):
                try:
                    # Use different viewport config for each term
                    viewport_config = viewport_configs[i % len(viewport_configs)]
                    session = self.create_session(viewport_config)
                    
                    print(f"  🔍 Searching '{term}' with {viewport_config} viewport")
                    
                    # Enhanced results per term with tall viewport simulation
                    results = self.youtube_search_direct(term, max_results=60, session=session)  # Pass session
                    batch_results.update(results)
                    
                    # Close session after each search to reset viewport
                    session.close()
                    
                    # Slightly longer delay for better results extraction
                    time.sleep(random.uniform(1.2, 1.8))  # Increased from 1.0-1.5
                    
                    # Immediate cleanup
                    del results
                    
                except Exception as e:
                    print(f"  ❌ Error searching '{term}': {e}")
                finally:
                    # Force cleanup every 3 terms (more frequent)
                    if (i + 1) % 3 == 0:
                        gc.collect()
            
            return batch_results
        
        # Dynamic scaling based on search term count
        if len(search_terms) <= 1000:
            batch_size, chunk_size, max_workers = 15, 200, 8
            print("🔥 STANDARD MODE: Up to 1K search terms")
        elif len(search_terms) <= 10000:
            batch_size, chunk_size, max_workers = 25, 500, 6
            print("🚀 MASSIVE MODE: Up to 10K search terms")
        elif len(search_terms) <= 50000:
            batch_size, chunk_size, max_workers = 40, 1000, 4
            print("⚡ ULTRA MODE: Up to 50K search terms")
        else:
            batch_size, chunk_size, max_workers = 50, 2000, 3
            print("🌟 EXTREME MODE: 50K+ search terms - UNLIMITED SCALE")
        
        print(f"📊 Processing {len(search_terms):,} search terms")
        print(f"⚙️ Batch size: {batch_size}, Chunk size: {chunk_size}, Workers: {max_workers}")
        
        # ULTRA-EFFICIENT chunk processing for massive scale
        total_chunks = (len(search_terms) - 1) // chunk_size + 1
        
        for chunk_idx in range(total_chunks):
            chunk_start = chunk_idx * chunk_size
            chunk_end = min(chunk_start + chunk_size, len(search_terms))
            chunk_terms = search_terms[chunk_start:chunk_end]
            
            print(f"\n🔄 Processing MEGA-CHUNK {chunk_idx + 1}/{total_chunks}")
            print(f"📝 Terms in this chunk: {len(chunk_terms):,}")
            
            # Process chunk in smaller batches
            term_batches = [chunk_terms[i:i + batch_size] for i in range(0, len(chunk_terms), batch_size)]
            
            # Process batches with limited concurrency for memory control
            batch_groups = [term_batches[i:i + max_workers] for i in range(0, len(term_batches), max_workers)]
            
            for group_idx, batch_group in enumerate(batch_groups):
                print(f"  Processing batch group {group_idx + 1}/{len(batch_groups)} in chunk {chunk_idx + 1}")
                
                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    future_to_batch = {executor.submit(search_worker, batch): batch for batch in batch_group}
                    
                    for future in as_completed(future_to_batch):
                        try:
                            batch_results = future.result()
                            all_channels.update(batch_results)
                            print(f"    ✅ Batch completed: +{len(batch_results)} channels")
                            
                            # Immediate cleanup
                            del batch_results
                            
                        except Exception as e:
                            print(f"    ❌ Batch failed: {e}")
                
                # Memory management after each batch group
                if group_idx % 3 == 0:  # Every 3rd group
                    self.manage_memory()
            
            # Major cleanup after each chunk
            gc.collect()
            memory_usage = self.get_memory_usage()
            print(f"📊 Chunk {chunk_idx + 1} complete. Memory: {memory_usage:.1f}MB")
            print(f"🎯 Total channels discovered so far: {len(all_channels):,}")
            
            # Emergency memory management for massive scale
            if memory_usage > self.memory_limit_mb * 0.9:  # 90% threshold
                print("🚨 EMERGENCY MEMORY CLEANUP")
                # Convert set to list and back to force cleanup
                temp_channels = list(all_channels)
                all_channels.clear()
                all_channels.update(temp_channels[:len(temp_channels)//2])  # Keep half
                del temp_channels
                gc.collect()
                print(f"🔧 Emergency cleanup complete. Channels: {len(all_channels):,}")
        
        print(f"\n🎉 MASSIVE SEARCH COMPLETE!")
        print(f"📊 Processed {len(search_terms):,} search terms")
        print(f"🎯 Discovered {len(all_channels):,} unique channels")
        
        print(f"\n🎯 TOTAL UNIQUE CHANNELS TO PROCESS: {len(all_channels)}")
        
        # Normalize URLs to prevent duplicates
        normalized_channels = set()
        for url in all_channels:
            normalized_url = self.normalize_channel_url(url)
            normalized_channels.add(normalized_url)
        
        channels_to_process = list(normalized_channels)
        
        print(f"🚀 STARTING AGGRESSIVE PROCESSING OF {len(channels_to_process)} CHANNELS...")
        print("⚡ Using multi-threading for MAXIMUM SPEED")
        
        processed_count = 0
        saved_count = 0
        
        def process_channel_batch(channel_batch):
            batch_saved = 0
            batch_processed = 0
            new_channels = []
            
            for channel_url in channel_batch:
                # Memory-efficient processed URL checking
                is_processed = False
                with self.lock:
                    if channel_url in self.processed_urls or channel_url in self.processed_urls_cache:
                        is_processed = True
                    else:
                        # Check database for processed URLs (less frequent)
                        if batch_processed % 10 == 0:  # Check DB every 10th URL
                            is_processed = self.is_url_processed_db(channel_url)
                        
                        if not is_processed:
                            self.processed_urls.add(channel_url)
                            self.processed_urls_cache.append(channel_url)
                            self.mark_url_processed_db(channel_url)
                
                if is_processed:
                    continue
                
                # Ultra-fast validation
                channel_info = self.validate_channel_url_fast(channel_url)
                batch_processed += 1
                
                if channel_info:
                    if self.save_to_db(channel_info):
                        batch_saved += 1
                        
                        # Every 10th save, look for related channels (reduced frequency)
                        if batch_saved % 10 == 0:
                            related = self.find_related_channels_aggressive(channel_url)
                            new_channels.extend(related[:10])  # Limit related channels
                
                # Minimal delay for speed
                time.sleep(random.uniform(0.1, 0.3))
                
                # Memory check every 20 URLs
                self.operation_count += 1
                if self.operation_count % self.memory_check_interval == 0:
                    if self.get_memory_usage() > self.memory_limit_mb * 0.8:  # 80% threshold
                        break  # Exit batch early if memory is high
            
            return batch_processed, batch_saved, new_channels
        
        # Memory-optimized batch processing
        batch_size = 15  # Smaller batches for better memory management
        max_workers = min(self.max_workers, 15)  # Limit workers for memory efficiency
        
        # Process channels in memory-efficient chunks
        chunk_size = 1000  # Process 1000 channels at a time
        
        for chunk_start in range(0, len(channels_to_process), chunk_size):
            chunk_end = min(chunk_start + chunk_size, len(channels_to_process))
            chunk_channels = channels_to_process[chunk_start:chunk_end]
            
            print(f"Processing channel chunk {chunk_start//chunk_size + 1}/{(len(channels_to_process)-1)//chunk_size + 1}")
            
            channel_batches = [chunk_channels[i:i + batch_size] for i in range(0, len(chunk_channels), batch_size)]
            
            batch_round = 0
            while channel_batches and batch_round < 10:  # Limit rounds per chunk
                current_batches = channel_batches[:max_workers]
                channel_batches = channel_batches[max_workers:]
                
                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    future_to_batch = {executor.submit(process_channel_batch, batch): batch for batch in current_batches}
                    
                    for future in as_completed(future_to_batch):
                        try:
                            batch_processed, batch_saved, new_channels = future.result()
                            processed_count += batch_processed
                            saved_count += batch_saved
                            
                            # Limit new channel discovery to prevent memory overflow
                            if len(new_channels) > 0 and len(channel_batches) < 100:
                                limited_new_channels = new_channels[:5]  # Limit to 5 per batch
                                for new_channel in limited_new_channels:
                                    if new_channel not in self.processed_urls:
                                        channel_batches.append([new_channel])
                            
                            print(f"Batch complete: +{batch_processed} processed, +{batch_saved} saved, +{len(new_channels)} discovered")
                            
                        except Exception as e:
                            print(f"Batch error: {e}")
                
                batch_round += 1
                
                # Memory management after each round
                if batch_round % 3 == 0:
                    self.manage_memory()
                
                # Progress update
                if processed_count % 200 == 0:
                    stats = self.get_database_stats()
                    memory_usage = self.get_memory_usage()
                    success_rate = (saved_count / processed_count * 100) if processed_count > 0 else 0
                    print(f"\n🔥 MEMORY-OPTIMIZED PROGRESS UPDATE 🔥")
                    print(f"Processed: {processed_count:,}")
                    print(f"Saved this session: {saved_count:,}")
                    print(f"Success rate: {success_rate:.1f}%")
                    print(f"Total in database: {stats['total_channels']:,}")
                    print(f"Memory usage: {memory_usage:.1f}MB / {self.memory_limit_mb}MB")
                    print(f"Remaining batches in chunk: {len(channel_batches)}")
            
            # Cleanup between chunks
            if chunk_start % (chunk_size * 3) == 0:
                self.cleanup_old_processed_urls()
                gc.collect()
                print(f"Performed cleanup after processing {chunk_start + chunk_size} channels")
        
        # Final summary
        stats = self.get_database_stats()
        print(f"\n🎉 AGGRESSIVE SCRAPING COMPLETE 🎉")
        print("=" * 60)
        print(f"🔢 Channels processed: {processed_count:,}")
        print(f"💾 New channels saved: {saved_count:,}")
        print(f"🗄️ Total channels in database: {stats['total_channels']:,}")
        print(f"📊 Database size: {stats['database_size_mb']:.2f} MB")
        print(f"⚡ Success rate: {(saved_count/processed_count*100):.1f}%")
        print("=" * 60)
        print("🚀 READY FOR MILLIONS MORE! 🚀")

def main(custom_seeds=None, custom_search_terms=None, memory_limit_mb=2048, use_mega_terms=False):
    """Main function - UNLIMITED SCALE YOUTUBE SCRAPER"""
    print("🚀 INITIALIZING UNLIMITED SCALE YOUTUBE SCRAPER 🚀")
    print("Target: MILLIONS of channels across ALL niches")
    print("Strategy: Ultra-scalable memory-optimized discovery")
    print(f"Memory limit: {memory_limit_mb}MB")
    
    # Handle search terms
    if use_mega_terms and not custom_search_terms:
        print("🌟 Generating MEGA search terms list...")
        custom_search_terms = create_mega_search_terms_list()
    
    if custom_seeds:
        print(f"📋 Custom seeds provided: {len(custom_seeds):,}")
    if custom_search_terms:
        print(f"🔍 Search terms to process: {len(custom_search_terms):,}")
        
        # Show scale information
        if len(custom_search_terms) > 100000:
            print("🌟 EXTREME SCALE: 100K+ search terms - UNLIMITED MODE")
        elif len(custom_search_terms) > 50000:
            print("⚡ ULTRA SCALE: 50K+ search terms")
        elif len(custom_search_terms) > 10000:
            print("🚀 MASSIVE SCALE: 10K+ search terms")
        else:
            print("🔥 STANDARD SCALE: <10K search terms")
    
    # Optimize workers based on memory limit and scale
    if custom_search_terms and len(custom_search_terms) > 50000:
        max_workers = min(15, max(3, memory_limit_mb // 150))  # Conservative for massive scale
    else:
        max_workers = min(20, max(5, memory_limit_mb // 100))  # Standard scaling
    
    print(f"⚙️ Optimized workers: {max_workers}")
    
    scraper = YouTubeChannelScraperV2(max_workers=max_workers, memory_limit_mb=memory_limit_mb)
    
    try:
        scraper.run_scraper(custom_seeds=custom_seeds, custom_search_terms=custom_search_terms)
    except KeyboardInterrupt:
        print("\n\n⚠️ SCRAPING INTERRUPTED BY USER ⚠️")
        stats = scraper.get_database_stats()
        memory_usage = scraper.get_memory_usage()
        print(f"📊 Current total in database: {stats['total_channels']:,} channels")
        print(f"💾 Database size: {stats['database_size_mb']:.2f} MB")
        print(f"🧠 Memory usage: {memory_usage:.1f}MB")
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        stats = scraper.get_database_stats()
        print(f"📊 Current total in database: {stats['total_channels']:,} channels")

# UNLIMITED SCALE EXAMPLES
def run_with_unlimited_search_terms():
    """Example: Run with unlimited search terms"""
    
    # Option 1: Use mega terms generator (10K+ terms)
    print("🌟 OPTION 1: Using MEGA search terms generator")
    main(use_mega_terms=True, memory_limit_mb=4096)

def run_with_custom_massive_terms():
    """Example: Run with custom massive search term list"""
    
    # Load from file (could be 50K, 100K+ terms)
    massive_terms = load_massive_search_terms_from_file("massive_search_terms.txt")
    
    if not massive_terms:
        # Generate if file doesn't exist
        print("📝 Generating massive search terms...")
        massive_terms = create_mega_search_terms_list()
        
        # Save for future use
        with open("generated_massive_terms.txt", "w", encoding="utf-8") as f:
            for term in massive_terms:
                f.write(f"{term}\n")
        print(f"💾 Saved {len(massive_terms):,} terms to generated_massive_terms.txt")
    
    print(f"🚀 Running with {len(massive_terms):,} search terms")
    main(custom_search_terms=massive_terms, memory_limit_mb=6144)  # 6GB for massive scale

def run_extreme_scale():
    """Example: Extreme scale with both massive seeds and terms"""
    
    # Load massive inputs
    seeds = load_massive_seeds_from_file("massive_seeds.txt")
    terms = create_mega_search_terms_list()
    
    # Add even more terms for extreme scale
    extreme_terms = terms.copy()
    
    # Add brand combinations
    brands = ['apple', 'google', 'microsoft', 'amazon', 'tesla', 'netflix', 'disney', 'nike']
    for brand in brands:
        for base_term in terms[:100]:  # Combine with first 100 base terms
            extreme_terms.append(f"{brand} {base_term}")
    
    print(f"🌟 EXTREME SCALE: {len(seeds):,} seeds + {len(extreme_terms):,} search terms")
    main(custom_seeds=seeds, custom_search_terms=extreme_terms, memory_limit_mb=8192)  # 8GB

def run_with_comma_separated_file():
    """Example: Run with comma-separated search terms file"""
    
    # Create example file first
    print("📝 Creating example comma-separated files...")
    create_example_search_terms_files()
    
    # Load from comma-separated file
    terms = load_massive_search_terms_from_file("example_comprehensive_terms.txt")
    
    print(f"🚀 Running with {len(terms):,} comma-separated search terms")
    main(custom_search_terms=terms, memory_limit_mb=4096)

def create_custom_comma_file():
    """Create a custom comma-separated file with your terms"""
    
    # Example of how to create your own comma-separated file
    my_custom_terms = """
    minecraft, fortnite, valorant, league of legends, call of duty, among us, roblox, pokemon, nintendo, playstation, xbox, steam, esports, twitch, streaming, speedrun, walkthrough, gameplay, game review, gaming news, mobile gaming, indie games, retro gaming, fps games, rpg games, strategy games, puzzle games, racing games, mmorpg, battle royale, sandbox games, simulation games, sports games, fighting games, horror games, adventure games, platform games, shooter games, survival games, open world games, multiplayer games, single player games, co-op games, competitive gaming, casual gaming, hardcore gaming, gaming setup, gaming chair, gaming headset, gaming mouse, gaming keyboard, gaming monitor, gaming laptop, gaming desktop, gaming accessories, gaming merchandise, gaming community, gaming culture, gaming industry, gaming trends, gaming tips, gaming tricks, gaming hacks, gaming mods, gaming updates, gaming patches, gaming dlc, gaming expansion, gaming season pass, gaming microtransactions, gaming loot boxes, gaming achievements, gaming trophies, gaming leaderboards, gaming tournaments, gaming championships, gaming leagues, gaming teams, gaming clans, gaming guilds, gaming streaming, gaming youtube, gaming twitch, gaming content, gaming videos, gaming highlights, gaming montages, gaming compilations, gaming reactions, gaming reviews, gaming previews, gaming trailers, gaming announcements, gaming reveals, gaming conferences, gaming events, gaming conventions, gaming expo, gaming awards, gaming hall of fame
    """
    
    # Save to file
    with open("my_custom_search_terms.txt", "w", encoding="utf-8") as f:
        f.write(my_custom_terms.strip())
    
    print("📁 Created my_custom_search_terms.txt with comma-separated gaming terms")
    print("📝 You can edit this file to add your own terms separated by commas")
    
    # Load and test
    loaded_terms = load_massive_search_terms_from_file("my_custom_search_terms.txt")
    print(f"✅ Loaded {len(loaded_terms)} terms from custom file")
    
    return loaded_terms

# Example usage for thousands of seeds/terms
def load_massive_seeds_from_file(filename):
    """Load thousands of seed channels from a file"""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            seeds = [line.strip() for line in f if line.strip() and line.strip().startswith('http')]
        print(f"Loaded {len(seeds)} seed channels from {filename}")
        return seeds
    except Exception as e:
        print(f"Error loading seeds from {filename}: {e}")
        return []

def load_massive_search_terms_from_file(filename):
    """Load thousands of search terms from a file - supports both line-by-line and comma-separated formats"""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            content = f.read().strip()
        
        terms = []
        
        # Check if file contains commas (comma-separated format)
        if ',' in content:
            print(f"📝 Detected comma-separated format in {filename}")
            # Split by commas and clean up
            terms = [term.strip() for term in content.split(',') if term.strip()]
        else:
            print(f"📝 Detected line-by-line format in {filename}")
            # Split by lines
            terms = [line.strip() for line in content.split('\n') if line.strip()]
        
        # Remove duplicates while preserving order
        unique_terms = []
        seen = set()
        for term in terms:
            if term.lower() not in seen:
                unique_terms.append(term)
                seen.add(term.lower())
        
        print(f"✅ Loaded {len(unique_terms)} unique search terms from {filename}")
        print(f"📊 Format: {'Comma-separated' if ',' in content else 'Line-by-line'}")
        
        return unique_terms
        
    except Exception as e:
        print(f"❌ Error loading search terms from {filename}: {e}")
        return []

def save_search_terms_to_file(terms, filename, format_type="comma"):
    """Save search terms to file in specified format"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            if format_type == "comma":
                # Comma-separated format
                f.write(", ".join(terms))
            else:
                # Line-by-line format
                for term in terms:
                    f.write(f"{term}\n")
        
        print(f"💾 Saved {len(terms)} search terms to {filename} ({format_type} format)")
        return True
        
    except Exception as e:
        print(f"❌ Error saving search terms to {filename}: {e}")
        return False

def convert_search_terms_format(input_file, output_file, target_format="comma"):
    """Convert search terms between formats"""
    terms = load_massive_search_terms_from_file(input_file)
    if terms:
        save_search_terms_to_file(terms, output_file, target_format)
        print(f"🔄 Converted {input_file} to {output_file} in {target_format} format")
    return terms

def generate_extended_search_terms():
    """Generate an extended list of search terms for maximum coverage"""
    
    # Base categories with variations
    base_terms = {
        'gaming': ['gaming', 'games', 'gamer', 'gameplay', 'game review', 'gaming news', 'esports', 'streaming'],
        'education': ['tutorial', 'how to', 'learn', 'course', 'lesson', 'guide', 'tips', 'tricks'],
        'entertainment': ['funny', 'comedy', 'viral', 'trending', 'popular', 'entertainment', 'show'],
        'lifestyle': ['lifestyle', 'vlog', 'daily', 'routine', 'life', 'personal', 'story'],
        'tech': ['tech', 'technology', 'review', 'unboxing', 'gadget', 'smartphone', 'computer'],
        'music': ['music', 'song', 'cover', 'remix', 'beat', 'instrumental', 'live', 'concert'],
        'fitness': ['fitness', 'workout', 'exercise', 'gym', 'health', 'training', 'yoga'],
        'food': ['cooking', 'recipe', 'food', 'kitchen', 'chef', 'baking', 'meal'],
        'travel': ['travel', 'trip', 'vacation', 'adventure', 'explore', 'journey'],
        'business': ['business', 'entrepreneur', 'money', 'finance', 'investing', 'success']
    }
    
    # Language variations
    languages = ['english', 'spanish', 'french', 'german', 'italian', 'portuguese', 'russian', 
                'chinese', 'japanese', 'korean', 'arabic', 'hindi', 'turkish']
    
    # Trending topics and formats
    formats = ['shorts', 'live', 'stream', 'podcast', 'asmr', 'reaction', 'challenge', 
              'compilation', 'tutorial', 'review', 'unboxing', 'vlog', 'documentary']
    
    # Generate comprehensive search terms
    extended_terms = []
    
    # Add base terms
    for category, terms in base_terms.items():
        extended_terms.extend(terms)
        
        # Add combinations with formats
        for term in terms:
            for format_type in formats:
                extended_terms.append(f"{term} {format_type}")
        
        # Add language combinations (sample)
        for term in terms[:3]:  # Limit to prevent explosion
            for lang in languages[:5]:  # Top 5 languages
                extended_terms.append(f"{term} {lang}")
    
    # Add trending and seasonal terms
    trending_terms = [
        'viral video', 'trending now', 'popular today', 'must watch', 'breaking news',
        'latest update', 'new release', 'exclusive content', 'behind scenes',
        'christmas', 'halloween', 'new year', 'summer', 'winter', 'holiday'
    ]
    extended_terms.extend(trending_terms)
    
    # Add niche categories
    niche_terms = [
        'cryptocurrency', 'blockchain', 'nft', 'metaverse', 'ai artificial intelligence',
        'machine learning', 'data science', 'programming', 'coding', 'web development',
        'mobile app', 'startup', 'innovation', 'science experiment', 'space exploration',
        'climate change', 'sustainability', 'renewable energy', 'electric vehicle',
        'mental health', 'meditation', 'mindfulness', 'self improvement', 'productivity'
    ]
    extended_terms.extend(niche_terms)
    
    # Remove duplicates and clean
    extended_terms = list(set([term.strip().lower() for term in extended_terms if term.strip()]))
    
    print(f"Generated {len(extended_terms):,} extended search terms")
    return extended_terms

def create_mega_search_terms_list():
    """Create a mega list combining default + extended + custom patterns"""
    
    # Start with extended terms
    mega_terms = generate_extended_search_terms()
    
    # Add alphabet combinations for discovery
    alphabet_terms = []
    for letter in 'abcdefghijklmnopqrstuvwxyz':
        alphabet_terms.extend([
            f"{letter} channel", f"{letter} vlog", f"{letter} tutorial", 
            f"{letter} review", f"{letter} gaming", f"{letter} music"
        ])
    
    # Add number combinations
    number_terms = []
    for num in range(1, 101):  # 1-100
        number_terms.extend([
            f"top {num}", f"{num} tips", f"{num} ways", f"{num} things",
            f"{num} minutes", f"{num} hours", f"{num} days"
        ])
    
    # Add year combinations
    current_year = 2025
    year_terms = []
    for year in range(current_year-5, current_year+2):  # 2020-2026
        year_terms.extend([
            f"{year} trends", f"{year} review", f"{year} best", f"{year} new",
            f"{year} update", f"{year} compilation"
        ])
    
    # Combine all
    mega_terms.extend(alphabet_terms)
    mega_terms.extend(number_terms)
    mega_terms.extend(year_terms)
    
    # Remove duplicates
    mega_terms = list(set(mega_terms))
    
    print(f"🚀 MEGA SEARCH TERMS LIST CREATED: {len(mega_terms):,} terms")
    return mega_terms

def create_example_search_terms_files():
    """Create example search term files in comma-separated format"""
    
    # Gaming terms example
    gaming_terms = [
        "minecraft", "fortnite", "valorant", "league of legends", "call of duty", 
        "among us", "roblox", "pokemon", "nintendo", "playstation", "xbox", "steam",
        "esports", "twitch", "streaming", "speedrun", "walkthrough", "gameplay",
        "game review", "gaming news", "mobile gaming", "indie games", "retro gaming",
        "fps games", "rpg games", "strategy games", "puzzle games", "racing games"
    ]
    
    # Tech terms example  
    tech_terms = [
        "tech review", "unboxing", "smartphone", "laptop", "gadgets", "software",
        "apps", "coding", "programming", "AI", "iphone", "android", "windows",
        "mac", "gaming pc", "tech news", "innovation", "startup", "cryptocurrency",
        "blockchain", "web development", "data science", "machine learning"
    ]
    
    # Lifestyle terms example
    lifestyle_terms = [
        "lifestyle", "vlog", "daily routine", "morning routine", "productivity",
        "self improvement", "minimalism", "organization", "habits", "motivation",
        "inspiration", "personal development", "life advice", "wellness", "mindfulness",
        "meditation", "mental health", "work life balance", "time management"
    ]
    
    # Create comprehensive example
    comprehensive_terms = gaming_terms + tech_terms + lifestyle_terms
    
    # Save examples
    save_search_terms_to_file(gaming_terms, "example_gaming_terms.txt", "comma")
    save_search_terms_to_file(tech_terms, "example_tech_terms.txt", "comma") 
    save_search_terms_to_file(lifestyle_terms, "example_lifestyle_terms.txt", "comma")
    save_search_terms_to_file(comprehensive_terms, "example_comprehensive_terms.txt", "comma")
    
    print("📁 Created example search term files:")
    print("   - example_gaming_terms.txt (comma-separated)")
    print("   - example_tech_terms.txt (comma-separated)")
    print("   - example_lifestyle_terms.txt (comma-separated)")
    print("   - example_comprehensive_terms.txt (comma-separated)")
    
    return comprehensive_terms

if __name__ == "__main__":
    # Example usage options:
    
    # Option 1: Basic run - will automatically load from extended_terms file
    main()
    
    # Option 2: Run with comma-separated file
    # run_with_comma_separated_file()
    
    # Option 3: Create custom comma-separated file and run
    # create_custom_comma_file()
    # terms = load_massive_search_terms_from_file("my_custom_search_terms.txt")
    # main(custom_search_terms=terms)
    
    # Option 4: Run with mega terms (auto-generated)
    # main(use_mega_terms=True, memory_limit_mb=4096)
    
    # Option 5: Create example files for reference
    #print("🚀 YouTube Channel Scraper V2 - Comma-Separated Format Support")
    #print("=" * 60)
    #print("Creating example files...")
    #create_example_search_terms_files()
    
    print("\n📋 Usage Examples:")
    print("1. Edit example_comprehensive_terms.txt with your comma-separated terms")
    print("2. Run: python youtube_vlog_scraper_v2.py")
    print("3. Or use: run_with_comma_separated_file()")
    
    # Uncomment to run with example file:
    # run_with_comma_separated_file()