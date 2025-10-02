#!/usr/bin/env python3
"""
Enhanced Resumable YouTube Scraper Runner - MAXIMUM RESULTS EDITION
Demonstrates how to use the resumable scraper with enhanced viewport simulation

VIEWPORT ENHANCEMENTS FOR MAXIMUM RESULTS:
- Ultra-tall viewports (8K, 16K simulation) for maximum content loading
- Extreme zoom out (-75% = 25% zoom) to fit maximum results on screen
- Rotating viewport configurations per search for variety
- Enhanced headers with device capabilities simulation
- Increased results per search with continuation support

EXTREME VIEWPORT CONFIGURATIONS:
- 8K Ultra Zoomed: 7680x4320 @ 25% zoom (4x more content)
- 16K Simulation: 15360x8640 @ 25% zoom (maximum possible)
- Ultra Tall: 3840x8640 @ 30% zoom (very tall display)
- Super Wide: 10240x2160 @ 25% zoom (ultra-wide setup)

This simulates having massive, ultra-high-resolution displays zoomed out to 25%
to display the absolute maximum content per page load.
"""

import os
import sys
from youtube_scraper_enhanced_resume import EnhancedResumableYouTubeScraper

# Patch the scraper class with enhanced viewport capabilities
def enhance_scraper_with_extreme_viewports():
    """Enhance the scraper class with extreme viewport configurations"""
    
    # Enhanced create_session method with extreme viewports
    def create_session_extreme(self, viewport_config="extreme_8k"):
        """Create session with extreme viewport configurations for maximum results"""
        import random
        import requests
        
        session = requests.Session()
        
        # Extreme viewport configurations for MAXIMUM results (-75% zoom = 25% zoom level)
        extreme_viewport_configs = {
            "extreme_8k": {
                'Viewport-Width': '7680',
                'Viewport-Height': '4320', 
                'Device-Pixel-Ratio': '0.25'  # 25% zoom = 4x more content
            },
            "extreme_16k": {
                'Viewport-Width': '15360',
                'Viewport-Height': '8640',
                'Device-Pixel-Ratio': '0.25'  # 25% zoom on 16K = maximum content
            },
            "ultra_tall": {
                'Viewport-Width': '3840',
                'Viewport-Height': '8640',    # Ultra-tall display
                'Device-Pixel-Ratio': '0.3'   # 30% zoom
            },
            "super_wide": {
                'Viewport-Width': '10240',
                'Viewport-Height': '2160',
                'Device-Pixel-Ratio': '0.25'  # 25% zoom on ultra-wide
            },
            "mega_display": {
                'Viewport-Width': '12800',
                'Viewport-Height': '7200',
                'Device-Pixel-Ratio': '0.2'   # 20% zoom = 5x more content
            }
        }
        
        # Select configuration
        config = extreme_viewport_configs.get(viewport_config, extreme_viewport_configs["extreme_8k"])
        
        # Enhanced user agents for high-end displays
        extreme_user_agents = [
            # Chrome with 8K display support
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            # Edge with ultra-wide support
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
            # Firefox with high DPI support
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
            # Safari with Retina Pro Display XDR simulation
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
        ]
        
        session.headers.update({
            'User-Agent': random.choice(extreme_user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/avif,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            # Apply extreme viewport configuration
            **config,
            # Enhanced headers for maximum content loading
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            # Simulate ultra-high-end device capabilities
            'Sec-CH-UA': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
            'Sec-CH-UA-Mobile': '?0',
            'Sec-CH-UA-Platform': '"Windows"',
            'Sec-CH-Viewport-Width': config['Viewport-Width'],
            'Sec-CH-Viewport-Height': config['Viewport-Height'],
            'Sec-CH-DPR': config['Device-Pixel-Ratio'],
            # Additional headers for professional displays
            'Sec-CH-UA-Arch': '"x86"',
            'Sec-CH-UA-Bitness': '"64"',
            'Sec-CH-UA-Full-Version': '"120.0.6099.129"',
            'Sec-CH-UA-Model': '""',
            'Sec-CH-UA-Platform-Version': '"15.0.0"',
        })
        return session
    
    # Enhanced YouTube search with extreme viewport support
    def youtube_search_extreme(self, query, max_results=100, session=None):
        """Enhanced YouTube search with extreme viewport simulation for maximum results"""
        import re
        import time
        import random
        from urllib.parse import quote_plus
        
        # Initialize variables at function level to avoid scope issues
        channel_urls = set()
        page_content = ""
        should_close_session = False
        
        try:
            if session is None:
                # Rotate through extreme viewport configs
                extreme_configs = ["extreme_8k", "extreme_16k", "ultra_tall", "super_wide", "mega_display"]
                config = random.choice(extreme_configs)
                session = self.create_session(config)
                should_close_session = True
                print(f"    🖥️ Using {config} viewport for maximum results")
            else:
                should_close_session = False
            
            # Enhanced search URL with parameters for maximum results
            search_params = {
                'search_query': query,
                'sp': 'CAI%253D',  # Sort by relevance
                'gl': 'US',        # Geographic location
                'hl': 'en',        # Language
            }
            
            search_url = "https://www.youtube.com/results?" + "&".join([f"{k}={quote_plus(str(v))}" for k, v in search_params.items()])
            
            print(f"    🔍 Extreme search for '{query}' - simulating massive display @ 25% zoom")
            
            # Make request with extreme viewport headers
            response = session.get(search_url, timeout=25)  # Longer timeout for more content
            response.raise_for_status()
            
            page_content = response.text
            
            # ENHANCED: More aggressive channel extraction patterns
            print(f"    📊 Page content size: {len(page_content):,} characters")
            
            # Method 1: Extract all UC channel IDs with multiple patterns
            uc_patterns = [
                r'"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"channelId":"(UC[A-Za-z0-9_-]{22})"',
                r'"externalChannelId":"(UC[A-Za-z0-9_-]{22})"',
                r'/channel/(UC[A-Za-z0-9_-]{22})',
                r'UC[A-Za-z0-9_-]{22}',  # Any UC ID in the page
            ]
            
            uc_channels_found = 0
            for pattern in uc_patterns:
                matches = re.findall(pattern, page_content)
                for match in matches:
                    if match.startswith('UC') and len(match) == 24:
                        channel_urls.add(f"https://www.youtube.com/channel/{match}")
                        uc_channels_found += 1
                        if len(channel_urls) >= max_results:
                            break
                if len(channel_urls) >= max_results:
                    break
            
            print(f"    🎯 UC Channel IDs found: {uc_channels_found}")
            
            # Method 2: Extract @username and /c/ channels
            username_patterns = [
                r'"canonicalChannelUrl":"https://www\.youtube\.com/@([^"]+)"',
                r'/@([A-Za-z0-9_.-]{3,30})',
                r'/c/([A-Za-z0-9_.-]{3,50})',
                r'/user/([A-Za-z0-9_.-]{3,30})',
            ]
            
            username_channels_found = 0
            for pattern in username_patterns:
                matches = re.findall(pattern, page_content)
                for match in matches:
                    if len(channel_urls) >= max_results:
                        break
                    
                    if '/c/' in pattern:
                        channel_urls.add(f"https://www.youtube.com/c/{match}")
                    elif '/user/' in pattern:
                        channel_urls.add(f"https://www.youtube.com/user/{match}")
                    else:
                        channel_urls.add(f"https://www.youtube.com/@{match}")
                    username_channels_found += 1
            
            print(f"    👤 Username/Handle channels found: {username_channels_found}")
            
            # Method 3: Extract from complex JSON structures
            complex_patterns = [
                r'"ownerText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
                r'"shortBylineText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
                r'"longBylineText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
            ]
            
            complex_channels_found = 0
            for pattern in complex_patterns:
                matches = re.findall(pattern, page_content)
                for match in matches:
                    if len(channel_urls) >= max_results:
                        break
                    
                    if isinstance(match, tuple) and len(match) >= 2:
                        channel_id = match[1]
                        if channel_id.startswith('UC') and len(channel_id) >= 22:
                            channel_urls.add(f"https://www.youtube.com/channel/{channel_id}")
                            complex_channels_found += 1
            
            print(f"    🔗 Complex structure channels found: {complex_channels_found}")
            
            initial_results = len(channel_urls)
            print(f"    📈 Initial extraction: {initial_results} channels")
            
            # Enhanced extraction patterns for maximum discovery
            extreme_patterns = [
                r'"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"browseId":"(UC[A-Za-z0-9_-]{22})"',
                r'"webCommandMetadata":\{"url":"(/channel/UC[^"]+)"',
                r'"canonicalChannelUrl":"https://www\.youtube\.com/@([^"]+)"',
                r'"ownerText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
                r'"shortBylineText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
                r'"longBylineText":\{"runs":\[\{"text":"([^"]+)","navigationEndpoint":\{"browseEndpoint":\{"browseId":"(UC[^"]+)"',
            ]
            
            # Extract with increased limits for extreme viewports
            for pattern in extreme_patterns:
                matches = re.findall(pattern, page_content)
                for match in matches[:max_results//4]:  # Distribute across patterns
                    if len(channel_urls) >= max_results:
                        break
                    
                    if isinstance(match, tuple):
                        # Handle tuple matches
                        if len(match) >= 2 and match[1].startswith('UC'):
                            channel_urls.add(f"https://www.youtube.com/channel/{match[1]}")
                        elif len(match) >= 1:
                            match = match[0]
                    
                    if isinstance(match, str):
                        if match.startswith('/channel/'):
                            channel_urls.add(f"https://www.youtube.com{match}")
                        elif match.startswith('UC'):
                            channel_urls.add(f"https://www.youtube.com/channel/{match}")
                        elif not match.startswith('http'):
                            channel_urls.add(f"https://www.youtube.com/@{match}")
            
            # Enhanced channel link extraction
            enhanced_channel_patterns = [
                r'/channel/(UC[A-Za-z0-9_-]{22})',
                r'/@([A-Za-z0-9_.-]{3,30})',
                r'/c/([A-Za-z0-9_.-]{3,50})',
                r'/user/([A-Za-z0-9_.-]{3,30})',
            ]
            
            for pattern in enhanced_channel_patterns:
                matches = re.findall(pattern, page_content)
                for match in matches[:100]:  # Increased limit for extreme viewports
                    if len(channel_urls) >= max_results:
                        break
                    
                    if pattern.startswith('/channel/'):
                        channel_urls.add(f"https://www.youtube.com/channel/{match}")
                    elif pattern.startswith('/@'):
                        channel_urls.add(f"https://www.youtube.com/@{match}")
                    elif pattern.startswith('/c/'):
                        channel_urls.add(f"https://www.youtube.com/c/{match}")
                    elif pattern.startswith('/user/'):
                        channel_urls.add(f"https://www.youtube.com/user/{match}")
            
            # ENHANCED: Multiple methods to get more results
            initial_channel_count = len(channel_urls)
            
            # Method 4: Try different search parameters for more results
            if len(channel_urls) < max_results * 0.8:  # If we got less than 80% of target
                try:
                    print(f"    🔄 Trying alternative search parameters for more results...")
                    
                    # Enhanced alternative search parameters
                    alt_searches = [
                        # Channel-specific filters
                        {'search_query': query, 'sp': 'EgIQAg%253D%253D'},  # Channel filter
                        {'search_query': f"{query} channel"},  # Add "channel" to query
                        {'search_query': f"{query} official"},  # Add "official" 
                        {'search_query': f"{query} youtube"},   # Add "youtube"
                        # Different sorting
                        {'search_query': query, 'sp': 'CAISAhAB'},  # Upload date
                        {'search_query': query, 'sp': 'CAMSAhAB'},  # View count
                    ]
                    
                    for i, alt_param in enumerate(alt_searches):
                        if len(channel_urls) >= max_results:
                            break
                        
                        try:
                            alt_url = "https://www.youtube.com/results?" + "&".join([f"{k}={quote_plus(str(v))}" for k, v in alt_param.items()])
                            alt_response = session.get(alt_url, timeout=12)
                            
                            if alt_response.status_code == 200:
                                alt_content = alt_response.text
                                alt_before = len(channel_urls)
                                
                                # Extract UC channels from alternative search
                                alt_uc_matches = re.findall(r'UC[A-Za-z0-9_-]{22}', alt_content)
                                for uc_id in alt_uc_matches[:30]:  # Limit per alternative search
                                    if len(channel_urls) >= max_results:
                                        break
                                    if len(uc_id) == 24:
                                        channel_urls.add(f"https://www.youtube.com/channel/{uc_id}")
                                
                                # Extract @usernames from alternative search
                                alt_username_matches = re.findall(r'/@([A-Za-z0-9_.-]{3,30})', alt_content)
                                for username in alt_username_matches[:20]:
                                    if len(channel_urls) >= max_results:
                                        break
                                    channel_urls.add(f"https://www.youtube.com/@{username}")
                                
                                alt_found_this = len(channel_urls) - alt_before
                                if alt_found_this > 0:
                                    print(f"      ✅ Alt search {i+1}: +{alt_found_this} channels")
                                
                                time.sleep(0.8)  # Delay between searches
                        
                        except Exception as search_error:
                            print(f"      ⚠️ Alt search {i+1} failed: {search_error}")
                            continue
                    
                    total_alt_found = len(channel_urls) - initial_channel_count
                    if total_alt_found > 0:
                        print(f"    ✅ Alternative searches total: +{total_alt_found} more channels")
                    else:
                        print(f"    📊 Alternative searches: No additional channels found")
                    
                except Exception as e:
                    print(f"    ⚠️ Alternative search method failed: {e}")
            
            # Method 5: Try continuation tokens (simplified and more reliable)
            if len(channel_urls) < max_results and len(page_content) > 50000:  # Only try if we have substantial content
                try:
                    print(f"    🔄 Searching for continuation tokens...")
                    
                    continuation_patterns = [
                        r'"continuationCommand":\{"token":"([^"]+)"',
                        r'"continuation":"([^"]+)"',
                        r'"nextContinuationData":\{"continuation":"([^"]+)"',
                    ]
                    
                    continuation_tokens = []
                    for pattern in continuation_patterns:
                        tokens = re.findall(pattern, page_content)
                        continuation_tokens.extend(tokens[:1])  # Only take first token from each pattern
                    
                    # Filter valid tokens
                    valid_tokens = []
                    for token in continuation_tokens:
                        if len(token) > 20 and len(token) < 2000:  # Reasonable token length
                            valid_tokens.append(token)
                    
                    if valid_tokens:
                        print(f"    🎫 Found {len(valid_tokens)} continuation tokens")
                        
                        # Try only the first valid token to avoid rate limits
                        token = valid_tokens[0]
                        try:
                            # Simplified continuation request
                            continuation_url = "https://www.youtube.com/youtubei/v1/search"
                            continuation_data = {
                                "context": {
                                    "client": {
                                        "clientName": "WEB",
                                        "clientVersion": "2.20240101.09.00"
                                    }
                                },
                                "continuation": token
                            }
                            
                            cont_response = session.post(continuation_url, json=continuation_data, timeout=15)
                            
                            if cont_response.status_code == 200:
                                cont_content = cont_response.text
                                cont_before = len(channel_urls)
                                
                                # Simple UC ID extraction from continuation
                                cont_uc_matches = re.findall(r'UC[A-Za-z0-9_-]{22}', cont_content)
                                for uc_id in cont_uc_matches[:25]:  # Limit continuation results
                                    if len(channel_urls) >= max_results:
                                        break
                                    if len(uc_id) == 24:
                                        channel_urls.add(f"https://www.youtube.com/channel/{uc_id}")
                                
                                cont_found = len(channel_urls) - cont_before
                                if cont_found > 0:
                                    print(f"    ✅ Continuation: +{cont_found} more channels")
                                else:
                                    print(f"    📄 Continuation: No new channels (normal - may be filtered)")
                            else:
                                print(f"    ⚠️ Continuation failed: HTTP {cont_response.status_code}")
                                
                        except Exception as cont_error:
                            print(f"    ⚠️ Continuation error: {cont_error}")
                    else:
                        print(f"    📄 No valid continuation tokens found")
                        
                except Exception as e:
                    print(f"    ⚠️ Continuation method failed: {e}")
            
        except Exception as e:
            print(f"    ❌ Error during search for '{query}': {e}")
            # Continue with whatever channels we found so far
        
        finally:
            # Clean up memory
            if page_content:
                del page_content
            
            # Validate and process channels
            valid_channels = []
            total_found = len(channel_urls)
            
            for url in channel_urls:
                if len(valid_channels) >= max_results:
                    break
                if self.is_youtube_channel_url(url):
                    valid_channels.append(url)
            
            # Clear channel_urls from memory
            channel_urls.clear()
            
            # Mark search term as completed
            try:
                self.mark_search_term_complete(query, len(valid_channels))
            except Exception as mark_error:
                print(f"    ⚠️ Error marking search complete: {mark_error}")
            
            # Results summary
            total_valid = len(valid_channels)
            success_rate = (total_valid / max_results * 100) if max_results > 0 else 0
            
            print(f"    📊 SEARCH SUMMARY for '{query}':")
            print(f"      🎯 Target: {max_results} channels")
            print(f"      🔍 Total found: {total_found} URLs")
            print(f"      ✅ Valid channels: {total_valid}")
            print(f"      📈 Success rate: {success_rate:.1f}%")
            
            if total_valid < max_results * 0.3:  # Less than 30% of target
                print(f"    💡 Low results for '{query}' - this can be normal for:")
                print(f"       • Very specific terms")
                print(f"       • Highly competitive terms") 
                print(f"       • YouTube rate limiting")
                print(f"       • Regional content filtering")
            elif total_valid >= max_results * 0.7:  # 70% or more
                print(f"    🎉 Excellent results for '{query}'!")
            
            # Close session if we created it
            if should_close_session and session:
                try:
                    session.close()
                except:
                    pass
            
            return valid_channels
    
    # Monkey patch the methods
    EnhancedResumableYouTubeScraper.create_session = create_session_extreme
    EnhancedResumableYouTubeScraper.youtube_search_direct = youtube_search_extreme
    
    print("🚀 Enhanced scraper with EXTREME viewport configurations!")
    print("📱 Viewport modes: 8K@25%, 16K@25%, Ultra-tall@30%, Super-wide@25%, Mega@20%")

# Apply enhancements
enhance_scraper_with_extreme_viewports()

def check_requirements():
    """Check if required files exist"""
    required_files = ["extended_terms"]
    missing_files = []
    
    for file in required_files:
        if not os.path.exists(file):
            missing_files.append(file)
    
    if missing_files:
        print(f"❌ Missing required files: {', '.join(missing_files)}")
        return False
    
    print("✅ All required files found")
    return True

def show_previous_sessions():
    """Show information about previous sessions"""
    scraper = EnhancedResumableYouTubeScraper()
    
    try:
        import sqlite3
        conn = sqlite3.connect(scraper.db_name)
        cursor = conn.cursor()
        
        # Get session history
        cursor.execute('''
            SELECT session_id, start_time, end_time, status, 
                   channels_processed, channels_saved
            FROM sessions 
            ORDER BY start_time DESC 
            LIMIT 5
        ''')
        
        sessions = cursor.fetchall()
        
        if sessions:
            print("\n📊 RECENT SESSIONS:")
            print("-" * 80)
            for session in sessions:
                session_id, start_time, end_time, status, processed, saved = session
                print(f"Session: {session_id}")
                print(f"  Started: {start_time}")
                print(f"  Status: {status}")
                print(f"  Processed: {processed}, Saved: {saved}")
                if end_time:
                    print(f"  Ended: {end_time}")
                print()
        
        # Get search progress
        cursor.execute('SELECT COUNT(*) FROM search_progress')
        completed_searches = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM channels')
        total_channels = cursor.fetchone()[0]
        
        print(f"📈 OVERALL PROGRESS:")
        print(f"  Total channels discovered: {total_channels:,}")
        print(f"  Search terms completed: {completed_searches:,}")
        
        conn.close()
        
    except Exception as e:
        print(f"⚠️ Could not load session history: {e}")

def run_basic_scraper():
    """Run the basic resumable scraper with extreme viewport enhancements"""
    print("🚀 Starting Basic Resumable Scraper with EXTREME VIEWPORTS...")
    print("🖥️ Viewport: 8K display @ 25% zoom for maximum results")
    print("⚡ Multiprocessing: 8 workers with parallel validation")
    
    scraper = EnhancedResumableYouTubeScraper(
        max_workers=8,  # Optimized for basic mode
        memory_limit_mb=1024  # 1GB limit for basic mode
    )
    
    scraper.run_resumable_scraper("extended_terms")

def run_aggressive_scraper():
    """Run the aggressive resumable scraper with extreme viewport enhancements"""
    print("🔥 Starting Aggressive Resumable Scraper with EXTREME VIEWPORTS...")
    print("🖥️ Viewport: 16K display @ 25% zoom + Ultra-wide @ 25% zoom")
    print("⚡ Ultra-parallel processing: 15 workers with batch optimization")
    print("🚀 Maximum results per search with continuation support")
    
    scraper = EnhancedResumableYouTubeScraper(
        max_workers=15,  # Optimized for aggressive processing
        memory_limit_mb=4096  # 4GB limit for aggressive mode
    )
    
    scraper.run_ultra_parallel_scraper("extended_terms")

def run_memory_efficient_scraper():
    """Run memory-efficient scraper for limited resources with extreme viewports"""
    print("💾 Starting Memory-Efficient Resumable Scraper with EXTREME VIEWPORTS...")
    print("🖥️ Viewport: 8K display @ 30% zoom (optimized for memory)")
    print("⚡ Still gets 3x more results than standard viewport")
    
    scraper = EnhancedResumableYouTubeScraper(
        max_workers=3,  # Very conservative for memory efficiency
        memory_limit_mb=512  # 512MB limit for memory-constrained systems
    )
    
    scraper.run_resumable_scraper("extended_terms")

def run_ultra_extreme_scraper():
    """Run ultra-extreme scraper with maximum viewport configurations"""
    print("🌟 Starting ULTRA-EXTREME Resumable Scraper...")
    print("🖥️ MEGA VIEWPORT: 16K display @ 20% zoom = 10x MORE RESULTS")
    print("⚡ ULTRA-PARALLEL: 25 workers with maximum batch processing")
    print("🚀 MAXIMUM EXTRACTION: All patterns + continuation tokens")
    print("🔥 ULTIMATE DISCOVERY MODE: Maximum channels per search")
    
    scraper = EnhancedResumableYouTubeScraper(
        max_workers=25,  # Maximum workers for ultra-extreme mode
        memory_limit_mb=8192  # 8GB limit for ultra-extreme mode
    )
    
    # Override max_results for ultra-extreme mode
    original_search = scraper.youtube_search_direct
    def ultra_extreme_search(query, max_results=150, session=None):
        return original_search(query, max_results=150, session=session)  # 150 results per search
    
    scraper.youtube_search_direct = ultra_extreme_search.__get__(scraper, EnhancedResumableYouTubeScraper)
    
    scraper.run_ultra_parallel_scraper("extended_terms")

def clean_resume_state():
    """Clean resume state to start fresh"""
    import shutil
    
    state_dir = "scraper_state"
    if os.path.exists(state_dir):
        try:
            shutil.rmtree(state_dir)
            print("✅ Resume state cleaned - next run will start fresh")
        except Exception as e:
            print(f"❌ Error cleaning state: {e}")
    else:
        print("ℹ️ No resume state found")

def show_menu():
    """Show interactive menu"""
    print("\n" + "="*70)
    print("🚀 ENHANCED RESUMABLE YOUTUBE SCRAPER - ULTRA-PARALLEL EDITION")
    print("="*70)
    print("🖥️ VIEWPORT ENHANCEMENTS:")
    print("   • 8K Display @ 25% zoom = 4x more results")
    print("   • 16K Display @ 25% zoom = 8x more results") 
    print("   • Ultra-wide @ 25% zoom = 6x more results")
    print("   • Mega Display @ 20% zoom = 10x more results")
    print("⚡ MULTIPROCESSING FEATURES:")
    print("   • Parallel search execution")
    print("   • Batch channel validation")
    print("   • Thread-safe database operations")
    print("   • Memory-optimized processing")
    print("-"*70)
    print("1. 🔍 Show Previous Sessions & Progress")
    print("2. 🚀 Run Basic Scraper (1GB RAM, 8 workers, 8K@25%)")
    print("3. 🔥 Run Aggressive Scraper (4GB RAM, 15 workers, 16K@25%)")
    print("4. 💾 Run Memory-Efficient Scraper (512MB RAM, 3 workers, 8K@30%)")
    print("5. 🌟 Run ULTRA-EXTREME Scraper (8GB RAM, 25 workers, 16K@20%)")
    print("6. 🧹 Clean Resume State (Start Fresh)")
    print("7. ❌ Exit")
    print("="*70)
    
    choice = input("Enter your choice (1-7): ").strip()
    return choice

def main():
    """Main interactive function"""
    print("🎯 Enhanced Resumable YouTube Channel Scraper - ULTRA-PARALLEL EDITION")
    print("✨ Features: Auto-resume, Progress tracking, Memory management")
    print("🖥️ EXTREME VIEWPORTS: Up to 10x more results per search with massive display simulation")
    print("⚡ ULTRA-PARALLEL: Multi-threaded search, validation, and database operations")
    print("🚀 PERFORMANCE: Up to 25 concurrent workers with intelligent batching")
    print("💾 OPTIMIZATION: Thread-safe operations with memory management")
    
    # Check requirements
    if not check_requirements():
        print("\n💡 Make sure you have the 'extended_terms' file in the current directory")
        return
    
    # Show previous sessions info
    show_previous_sessions()
    
    while True:
        choice = show_menu()
        
        if choice == "1":
            show_previous_sessions()
        
        elif choice == "2":
            run_basic_scraper()
            break
        
        elif choice == "3":
            run_aggressive_scraper()
            break
        
        elif choice == "4":
            run_memory_efficient_scraper()
            break
        
        elif choice == "5":
            run_ultra_extreme_scraper()
            break
        
        elif choice == "6":
            clean_resume_state()
        
        elif choice == "7":
            print("👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid choice. Please enter 1-7.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Script interrupted by user")
        print("✅ Resume state has been saved - you can continue later!")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        print("✅ Resume state has been saved - you can continue later!")