import requests
import re
import sqlite3
import time
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import random

class YouTubeVlogScraper:
    def __init__(self, db_name="vlog_channels.db"):
        self.db_name = db_name
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.setup_database()
    
    def setup_database(self):
        """Initialize SQLite database with channels table"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY,
                name TEXT,
                url TEXT UNIQUE,
                subscribers TEXT,
                description TEXT,
                found_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
    
    def google_search(self, query, num_results=50):
        """Perform Google search and return YouTube channel URLs"""
        print(f"Searching: {query}")
        
        # URL encode the query
        import urllib.parse
        encoded_query = urllib.parse.quote_plus(query)
        search_url = f"https://www.google.com/search?q={encoded_query}&num={num_results}"
        
        try:
            response = self.session.get(search_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Debug: Save the HTML to see what we're getting
            print(f"Response status: {response.status_code}")
            
            # Extract YouTube channel URLs from search results
            channel_urls = set()
            links = soup.find_all('a', href=True)
            
            print(f"Total links found: {len(links)}")
            
            for link in links:
                href = link['href']
                
                # Handle different Google URL formats
                actual_url = None
                
                if '/url?q=' in href:
                    # Extract actual URL from Google redirect
                    try:
                        actual_url = href.split('/url?q=')[1].split('&')[0]
                        actual_url = urllib.parse.unquote(actual_url)
                    except:
                        continue
                elif href.startswith('http') and 'youtube.com' in href:
                    # Direct YouTube URL
                    actual_url = href
                elif href.startswith('/search?') or href.startswith('/url'):
                    # Skip Google internal links
                    continue
                
                if actual_url and self.is_youtube_channel_url(actual_url):
                    channel_urls.add(actual_url)
                    print(f"Found YouTube channel: {actual_url}")
            
            print(f"Found channels: {len(channel_urls)}")
            
            # If no channels found, let's try a different approach
            if len(channel_urls) == 0:
                print("No channels found with standard method, trying alternative extraction...")
                # Look for any YouTube URLs in the page text
                page_text = str(soup)
                youtube_urls = re.findall(r'https?://(?:www\.)?youtube\.com/(?:channel/|c/|@|user/)[^"\s<>&]+', page_text)
                
                for url in youtube_urls:
                    if self.is_youtube_channel_url(url):
                        channel_urls.add(url)
                        print(f"Found via regex: {url}")
                
                print(f"Total after regex search: {len(channel_urls)}")
            
            return list(channel_urls)
            
        except Exception as e:
            print(f"Error during Google search: {e}")
            return []
    
    def is_youtube_channel_url(self, url):
        """Check if URL is a valid YouTube channel URL"""
        if not url or 'youtube.com' not in url:
            return False
            
        youtube_patterns = [
            r'youtube\.com/channel/[^/\s]+',
            r'youtube\.com/c/[^/\s]+',
            r'youtube\.com/@[^/\s]+',
            r'youtube\.com/user/[^/\s]+',
            r'youtube\.com/[^/\s]+$'  # Handle direct channel URLs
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
    
    def duckduckgo_search(self, query, num_results=50):
        """Alternative search using DuckDuckGo"""
        print(f"Trying DuckDuckGo search: {query}")
        
        try:
            import urllib.parse
            encoded_query = urllib.parse.quote_plus(query)
            search_url = f"https://duckduckgo.com/html/?q={encoded_query}"
            
            response = self.session.get(search_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            channel_urls = set()
            links = soup.find_all('a', href=True)
            
            for link in links:
                href = link['href']
                
                if 'uddg=' in href:
                    # DuckDuckGo redirect format
                    try:
                        actual_url = href.split('uddg=')[1]
                        actual_url = urllib.parse.unquote(actual_url)
                        if self.is_youtube_channel_url(actual_url):
                            channel_urls.add(actual_url)
                    except:
                        continue
                elif href.startswith('http') and 'youtube.com' in href:
                    if self.is_youtube_channel_url(href):
                        channel_urls.add(href)
            
            print(f"DuckDuckGo found channels: {len(channel_urls)}")
            return list(channel_urls)
            
        except Exception as e:
            print(f"Error during DuckDuckGo search: {e}")
            return [] 
   
    def get_channel_info(self, channel_url):
        """Extract basic info from YouTube channel"""
        try:
            response = self.session.get(channel_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract channel name
            name = "Unknown"
            name_selectors = [
                'meta[property="og:title"]',
                'title',
                '[class*="channel-header-profile-image-container"] img'
            ]
            
            for selector in name_selectors:
                element = soup.select_one(selector)
                if element:
                    if element.name == 'meta':
                        name = element.get('content', '').strip()
                    elif element.name == 'title':
                        name = element.get_text().strip()
                        name = name.replace(' - YouTube', '')
                    elif element.name == 'img':
                        name = element.get('alt', '').strip()
                    
                    if name and name != "Unknown":
                        break
            
            # Extract subscriber count
            subscribers = "Unknown"
            subscriber_patterns = [
                r'(\d+(?:\.\d+)?[KMB]?) subscribers',
                r'(\d+(?:,\d+)*) subscribers'
            ]
            
            page_text = soup.get_text()
            for pattern in subscriber_patterns:
                match = re.search(pattern, page_text, re.IGNORECASE)
                if match:
                    subscribers = match.group(1)
                    break
            
            # Extract description
            description = "No description available"
            desc_selectors = [
                'meta[name="description"]',
                'meta[property="og:description"]'
            ]
            
            for selector in desc_selectors:
                element = soup.select_one(selector)
                if element:
                    desc = element.get('content', '').strip()
                    if desc:
                        description = desc[:500]  # Limit description length
                        break
            
            return {
                'name': name,
                'url': channel_url,
                'subscribers': subscribers,
                'description': description
            }
            
        except Exception as e:
            print(f"Error scraping {channel_url}: {e}")
            return None
    
    def save_to_db(self, channel_data):
        """Save channel data to SQLite database"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR IGNORE INTO channels (name, url, subscribers, description)
                VALUES (?, ?, ?, ?)
            ''', (
                channel_data['name'],
                channel_data['url'],
                channel_data['subscribers'],
                channel_data['description']
            ))
            
            conn.commit()
            conn.close()
            return cursor.rowcount > 0
            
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
    
    def get_seed_channels(self):
        """Return a list of known vlog channels as seeds"""
        seed_channels = [
            "https://www.youtube.com/@EmmaChamberlain",
            "https://www.youtube.com/@DavidDobrik",
            "https://www.youtube.com/@JamesCharles",
            "https://www.youtube.com/@LoganPaul",
            "https://www.youtube.com/@KSI",
            "https://www.youtube.com/@MrBeast",
            "https://www.youtube.com/@PewDiePie",
            "https://www.youtube.com/@Markiplier",
            "https://www.youtube.com/@jacksepticeye",
            "https://www.youtube.com/@DanTDM"
        ]
        print(f"Using {len(seed_channels)} seed channels")
        return seed_channels
    
    def find_related_channels(self, channel_url):
        """Try to find related channels from a channel's page"""
        try:
            response = self.session.get(channel_url + "/channels")
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Look for channel links in the page
                related_urls = set()
                page_text = str(soup)
                youtube_urls = re.findall(r'https?://(?:www\.)?youtube\.com/(?:channel/|c/|@|user/)[^"\s<>&]+', page_text)
                
                for url in youtube_urls:
                    if self.is_youtube_channel_url(url) and url != channel_url:
                        related_urls.add(url)
                
                return list(related_urls)[:5]  # Limit to 5 related channels
                
        except Exception as e:
            print(f"Error finding related channels for {channel_url}: {e}")
        
        return []  
  
    def run_scraper(self):
        """Main scraping loop"""
        search_terms = [
            "site:youtube.com vlog",
            "site:youtube.com daily vlog",
            "site:youtube.com lifestyle vlog",
            "site:youtube.com travel vlog",
            "site:youtube.com family vlog",
            "site:youtube.com morning routine vlog",
            "site:youtube.com day in my life",
            "site:youtube.com weekly vlog"
        ]
        
        total_saved = 0
        
        for term in search_terms:
            print(f"\n--- Processing search term: {term} ---")
            
            # Try Google search first
            channel_urls = self.google_search(term)
            
            # If Google didn't work, try DuckDuckGo
            if len(channel_urls) == 0:
                print("Google search returned no results, trying DuckDuckGo...")
                channel_urls = self.duckduckgo_search(term)
            
            # If still no results, try some known vlog channels as seeds
            if len(channel_urls) == 0 and term == search_terms[0]:
                print("No search results found, using seed channels...")
                channel_urls = self.get_seed_channels()
            
            saved_count = 0
            
            # Process initial channels and find related ones
            all_channels_to_process = list(channel_urls)
            processed_urls = set()
            
            for i, url in enumerate(all_channels_to_process, 1):
                if url in processed_urls:
                    continue
                    
                print(f"Processing channel {i}/{len(all_channels_to_process)}: {url}")
                processed_urls.add(url)
                
                # Get channel information
                channel_info = self.get_channel_info(url)
                
                if channel_info:
                    # Save to database
                    if self.save_to_db(channel_info):
                        saved_count += 1
                        print(f"✓ Saved: {channel_info['name']} ({channel_info['subscribers']} subscribers)")
                        
                        # Try to find related channels (only for successfully saved channels)
                        if saved_count % 5 == 0:  # Every 5th channel, look for related ones
                            related = self.find_related_channels(url)
                            for related_url in related:
                                if related_url not in processed_urls and related_url not in all_channels_to_process:
                                    all_channels_to_process.append(related_url)
                                    print(f"  → Added related channel: {related_url}")
                    else:
                        print(f"- Already exists: {channel_info['name']}")
                else:
                    print(f"✗ Failed to get info for: {url}")
                
                # Rate limiting to avoid being blocked
                time.sleep(random.uniform(2, 5))
            
            total_saved += saved_count
            total_in_db = self.get_total_channels()
            
            print(f"\nSaved: {saved_count}")
            print(f"Total in database: {total_in_db} channels")
            
            # Longer pause between search terms
            if term != search_terms[-1]:  # Don't sleep after last term
                print("Waiting before next search term...")
                time.sleep(random.uniform(10, 20))
        
        print(f"\n=== SCRAPING COMPLETE ===")
        print(f"Total channels saved this session: {total_saved}")
        print(f"Total channels in database: {self.get_total_channels()}")

def main():
    """Main function to run the scraper"""
    print("YouTube Vlog Channel Scraper")
    print("=" * 40)
    
    scraper = YouTubeVlogScraper()
    
    try:
        scraper.run_scraper()
    except KeyboardInterrupt:
        print("\n\nScraping interrupted by user.")
        print(f"Current total in database: {scraper.get_total_channels()} channels")
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        print(f"Current total in database: {scraper.get_total_channels()} channels")

if __name__ == "__main__":
    main()