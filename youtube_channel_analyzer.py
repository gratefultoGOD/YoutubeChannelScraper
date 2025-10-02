import sqlite3
import json
import time
import os
from typing import List, Dict, Any
from dataclasses import dataclass
import requests
from groq import Groq
import config

@dataclass
class VideoData:
    title: str
    description: str
    likes: int
    comments: int
    views: int

@dataclass
class ChannelData:
    name: str
    url: str
    description: str
    subscribers: str
    videos: List[VideoData]

class YouTubeChannelAnalyzer:
    def __init__(self, groq_api_key: str, youtube_api_key: str):
        self.groq_client = Groq(api_key=groq_api_key)
        self.youtube_api_key = youtube_api_key
        self.base_url = config.YOUTUBE_API_BASE_URL
        
    def get_channel_id_from_url(self, url: str) -> str:
        """Extract channel ID from various YouTube URL formats"""
        try:
            if "/channel/" in url:
                return url.split("/channel/")[1].split("?")[0].split("/")[0]
            elif "/@" in url:
                # Handle @username format - need to resolve to channel ID
                username = url.split("/@")[1].split("?")[0].split("/")[0]
                return self.get_channel_id_by_username(username)
            elif "/c/" in url:
                # Handle custom URL format
                custom_name = url.split("/c/")[1].split("?")[0].split("/")[0]
                return self.get_channel_id_by_custom_name(custom_name)
            elif "/user/" in url:
                # Handle /user/ format
                username = url.split("/user/")[1].split("?")[0].split("/")[0]
                return self.get_channel_id_by_username(username)
            else:
                # Try to extract from any YouTube URL using search
                return self.get_channel_id_by_search(url)
        except Exception as e:
            print(f"Error parsing URL {url}: {e}")
        return None
    
    def get_channel_id_by_search(self, url: str) -> str:
        """Fallback method to find channel by searching for the URL"""
        try:
            # Extract potential channel name from URL
            url_parts = url.replace("https://", "").replace("http://", "").replace("www.", "")
            if "youtube.com/" in url_parts:
                search_term = url_parts.split("youtube.com/")[-1].split("?")[0].split("/")[0]
                if search_term and search_term != "youtube.com":
                    response = requests.get(f"{self.base_url}/search", params={
                        "part": "snippet",
                        "q": search_term,
                        "type": "channel",
                        "maxResults": 1,
                        "key": self.youtube_api_key
                    })
                    data = response.json()
                    if data.get("items"):
                        return data["items"][0]["snippet"]["channelId"]
        except Exception as e:
            print(f"Error in fallback search for {url}: {e}")
        return None
    
    def get_channel_id_by_username(self, username: str) -> str:
        """Get channel ID by username - try multiple methods"""
        try:
            # Method 1: Try forUsername parameter (for old-style usernames)
            response = requests.get(f"{self.base_url}/channels", params={
                "part": "id",
                "forUsername": username,
                "key": self.youtube_api_key
            })
            data = response.json()
            if data.get("items"):
                return data["items"][0]["id"]
            
            # Method 2: Search for the channel by handle/username
            response = requests.get(f"{self.base_url}/search", params={
                "part": "snippet",
                "q": f"@{username}",
                "type": "channel",
                "maxResults": 5,
                "key": self.youtube_api_key
            })
            data = response.json()
            
            # Look for exact match in search results
            if data.get("items"):
                for item in data["items"]:
                    channel_title = item["snippet"]["title"].lower()
                    channel_handle = item["snippet"].get("customUrl", "").lower()
                    
                    # Check if this matches our username
                    if (username.lower() in channel_title or 
                        username.lower() == channel_handle.replace("@", "") or
                        f"@{username.lower()}" == channel_handle.lower()):
                        return item["snippet"]["channelId"]
                
                # If no exact match, return the first result
                return data["items"][0]["snippet"]["channelId"]
                
        except Exception as e:
            print(f"Error getting channel ID for username {username}: {e}")
        return None
    
    def get_channel_id_by_custom_name(self, custom_name: str) -> str:
        """Get channel ID by custom name - this is more complex, might need search"""
        try:
            response = requests.get(f"{self.base_url}/search", params={
                "part": "snippet",
                "q": custom_name,
                "type": "channel",
                "maxResults": 1,
                "key": self.youtube_api_key
            })
            data = response.json()
            if data.get("items"):
                return data["items"][0]["snippet"]["channelId"]
        except Exception as e:
            print(f"Error getting channel ID for custom name {custom_name}: {e}")
        return None
    
    def get_channel_details(self, channel_id: str) -> Dict[str, Any]:
        """Get channel details from YouTube API"""
        try:
            response = requests.get(f"{self.base_url}/channels", params={
                "part": "snippet,statistics",
                "id": channel_id,
                "key": self.youtube_api_key
            })
            data = response.json()
            if data.get("items"):
                return data["items"][0]
        except Exception as e:
            print(f"Error getting channel details for {channel_id}: {e}")
        return None
    
    def get_channel_videos(self, channel_id: str, max_results: int = None) -> List[Dict[str, Any]]:
        """Get latest videos from channel"""
        if max_results is None:
            max_results = config.MAX_VIDEOS_PER_CHANNEL
        try:
            # First get video IDs
            response = requests.get(f"{self.base_url}/search", params={
                "part": "id",
                "channelId": channel_id,
                "type": "video",
                "order": "date",
                "maxResults": max_results,
                "key": self.youtube_api_key
            })
            data = response.json()
            
            if not data.get("items"):
                return []
            
            video_ids = [item["id"]["videoId"] for item in data["items"]]
            
            # Get video details
            response = requests.get(f"{self.base_url}/videos", params={
                "part": "snippet,statistics",
                "id": ",".join(video_ids),
                "key": self.youtube_api_key
            })
            
            return response.json().get("items", [])
            
        except Exception as e:
            print(f"Error getting videos for channel {channel_id}: {e}")
        return []
    
    def extract_channel_data(self, db_channel: tuple) -> ChannelData:
        """Extract and enrich channel data from database"""
        channel_id = self.get_channel_id_from_url(db_channel[2])  # URL is at index 2
        
        if not channel_id:
            print(f"⚠️  Could not extract channel ID from URL: {db_channel[2]}")
            # Still return basic data from database
            return ChannelData(
                name=db_channel[1],
                url=db_channel[2],
                description=db_channel[4] or "",
                subscribers=db_channel[3] or "Unknown",
                videos=[]
            )
        
        # Get channel details
        channel_details = self.get_channel_details(channel_id)
        videos_data = self.get_channel_videos(channel_id)
        
        # Process videos
        videos = []
        for video in videos_data:
            stats = video.get("statistics", {})
            videos.append(VideoData(
                title=video["snippet"]["title"],
                description=video["snippet"]["description"][:500],  # Limit description
                likes=int(stats.get("likeCount", 0)),
                comments=int(stats.get("commentCount", 0)),
                views=int(stats.get("viewCount", 0))
            ))
        
        # Use API data if available, fallback to DB data
        if channel_details:
            snippet = channel_details["snippet"]
            stats = channel_details["statistics"]
            return ChannelData(
                name=snippet["title"],
                url=db_channel[2],
                description=snippet["description"][:1000],  # Limit description
                subscribers=stats.get("subscriberCount", "Unknown"),
                videos=videos
            )
        else:
            return ChannelData(
                name=db_channel[1],
                url=db_channel[2],
                description=db_channel[4] or "",
                subscribers=db_channel[3] or "Unknown",
                videos=videos
            )
    
    def analyze_channels_with_groq(self, channels: List[ChannelData]) -> Dict[str, Any]:
        """Analyze channels using Groq API"""
        
        # Prepare input data
        input_data = []
        for channel in channels:
            channel_info = {
                "name": channel.name,
                "url": channel.url,
                "description": channel.description,
                "subscribers": channel.subscribers,
                "videos": [
                    {
                        "title": video.title,
                        "description": video.description,
                        "likes": video.likes,
                        "comments": video.comments,
                        "views": video.views
                    } for video in channel.videos
                ]
            }
            input_data.append(channel_info)
        
        prompt = f"""
        Analyze the following YouTube channels and provide detailed analysis in JSON format.
        
        Channel Data:
        {json.dumps(input_data, indent=2)}
        
        For each channel, provide analysis focusing on:
        1. Content categorization and style
        2. Target audience demographics  
        3. Brand safety and commercial potential
        4. Sponsorship readiness and suitable brand types
        5. Unique selling points and competitive advantages
        
        Return ONLY a valid JSON object
        Ensure stable and classifiable outputs for each category.
        """
        
        # Define JSON schema for structured output
        json_schema = {
            "name": "channel_analysis",
            "description": "Comprehensive YouTube channel analysis with detailed categorization and commercial assessment",
            "schema": {
                "type": "object",
                "properties": {
                    "channels": {
                        "type": "array",
                        "description": "Array of analyzed YouTube channels with detailed insights",
                        "items": {
                            "type": "object",
                            "properties": {
                                "channel_name": {
                                    "type": "string",
                                    "description": "The official name/title of the YouTube channel"
                                },
                                "channel_url": {
                                    "type": "string",
                                    "description": "The complete URL of the YouTube channel"
                                },
                                "language": {
                                    "type": "string",
                                    "description": "Primary language of the channel's content",
                                    "enum": [
                                        "English", "Spanish", "French", "German", "Italian", "Portuguese", 
                                        "Russian", "Chinese (Mandarin)", "Chinese (Cantonese)", "Japanese", 
                                        "Korean", "Arabic", "Hindi", "Turkish", "Dutch", "Swedish", 
                                        "Norwegian", "Danish", "Finnish", "Polish", "Czech", "Hungarian", 
                                        "Romanian", "Bulgarian", "Greek", "Hebrew", "Thai", "Vietnamese", 
                                        "Indonesian", "Malay", "Filipino", "Urdu", "Bengali", "Tamil", 
                                        "Telugu", "Marathi", "Gujarati", "Punjabi", "Ukrainian", "Croatian", 
                                        "Serbian", "Slovak", "Slovenian", "Lithuanian", "Latvian", "Estonian", 
                                        "Icelandic", "Irish", "Welsh", "Catalan", "Basque", "Galician", 
                                        "Swahili", "Amharic", "Yoruba", "Hausa", "Zulu", "Afrikaans", 
                                        "Persian (Farsi)", "Kurdish", "Pashto", "Dari", "Uzbek", "Kazakh", 
                                        "Kyrgyz", "Tajik", "Turkmen", "Mongolian", "Tibetan", "Burmese", 
                                        "Khmer", "Lao", "Sinhala", "Nepali", "Bhutanese", "Maldivian",
                                        "Mixed Languages", "Unknown"
                                    ]
                                },
                                "analysis": {
                                    "type": "object",
                                    "description": "Comprehensive analysis of the channel's content, audience, and commercial potential",
                                    "properties": {
                                        "content_category": {
                                            "type": "string",
                                            "description": "Primary content category",
                                            "enum": [
                                                "Gaming", "Lifestyle", "Education", "Entertainment", "Tech Reviews",
                                                "Beauty & Fashion", "Travel", "Food & Cooking", "Music", "Sports",
                                                "News & Politics", "Comedy", "DIY & Crafts", "Health & Fitness",
                                                "Business & Finance", "Science & Technology", "Art & Design",
                                                "Automotive", "Real Estate", "Parenting & Family", "Pets & Animals",
                                                "Photography", "Film & Animation", "Nonprofit & Activism",
                                                "How-to & Style", "People & Blogs", "Autos & Vehicles",
                                                "Pets & Animals", "Science & Technology", "Howto & Style",
                                                "Nonprofits & Activism", "Mixed Content", "Other"
                                            ]
                                        },
                                        "content_style": {
                                            "type": "string",
                                            "description": "Detailed description of content style and presentation approach (e.g., 'Professional tutorials with high production value', 'Casual vlogs with authentic personality', 'Fast-paced entertainment with humor', 'Educational content with clear explanations')"
                                        },
                                        "target_audience": {
                                            "type": "object",
                                            "description": "Detailed demographic and psychographic profile of the channel's primary audience",
                                            "properties": {
                                                "age_range": {
                                                    "type": "string",
                                                    "description": "Primary age demographic",
                                                    "enum": ["13-17", "18-24", "25-34", "35-44", "45-54", "55-64", "65+", "Mixed ages"]
                                                },
                                                "gender": {
                                                    "type": "string",
                                                    "description": "Gender distribution of audience",
                                                    "enum": ["Primarily male", "Primarily female", "Balanced gender split", "Slight male skew", "Slight female skew", "Unknown"]
                                                },
                                                "interests": {
                                                    "type": "array",
                                                    "description": "List of primary interests and hobbies of the target audience",
                                                    "items": {
                                                        "type": "string",
                                                        "description": "Specific interest or hobby",
                                                        "enum": [
                                                            "gaming", "fashion", "technology", "fitness", "travel", "cooking", 
                                                            "music", "sports", "education", "entertainment", "beauty", "lifestyle",
                                                            "health", "finance", "business", "art", "photography", "movies",
                                                            "books", "science", "politics", "news", "comedy", "family",
                                                            "parenting", "relationships", "spirituality", "self-improvement",
                                                            "diy", "crafts", "automotive", "real-estate", "investing",
                                                            "cryptocurrency", "nature", "animals", "food", "shopping"
                                                        ]
                                                    }
                                                },
                                                "demographics": {
                                                    "type": "string",
                                                    "description": "Broader demographic and lifestyle characteristics",
                                                    "enum": [
                                                        "Urban millennials with disposable income",
                                                        "Students and young professionals", 
                                                        "Parents and families",
                                                        "Tech-savvy early adopters",
                                                        "Rural/suburban families",
                                                        "Senior citizens",
                                                        "Working professionals",
                                                        "Creative professionals",
                                                        "Entrepreneurs and business owners",
                                                        "Stay-at-home parents",
                                                        "College students",
                                                        "High school students",
                                                        "Retirees",
                                                        "International audience",
                                                        "Niche hobbyists",
                                                        "General mainstream audience"
                                                    ]
                                                }
                                            },
                                            "required": ["age_range", "gender", "interests", "demographics"]
                                        },
                                        "brand_safety": {
                                            "type": "object",
                                            "description": "Assessment of content appropriateness and safety for brand partnerships",
                                            "properties": {
                                                "score": {
                                                    "type": "number",
                                                    "minimum": 1,
                                                    "maximum": 10,
                                                    "description": "Brand safety score from 1-10 (1=high risk, 10=completely safe). Consider controversial topics, language, adult content, violence, political content, etc."
                                                },
                                                "concerns": {
                                                    "type": "array",
                                                    "description": "List of potential brand safety concerns or red flags",
                                                    "items": {
                                                        "type": "string",
                                                        "description": "Specific concern (e.g., 'occasional strong language', 'political commentary', 'adult themes', 'controversial topics', 'none identified')"
                                                    }
                                                },
                                                "suitability": {
                                                    "type": "string",
                                                    "description": "Overall brand safety assessment",
                                                    "enum": [
                                                        "Excellent - family-friendly content",
                                                        "Good - minor concerns", 
                                                        "Moderate - some risk factors",
                                                        "Low - significant concerns",
                                                        "Very Low - high risk content"
                                                    ]
                                                }
                                            },
                                            "required": ["score", "concerns", "suitability"]
                                        },
                                        "commercial_potential": {
                                            "type": "object",
                                            "description": "Assessment of the channel's potential for generating revenue and commercial partnerships",
                                            "properties": {
                                                "score": {
                                                    "type": "number",
                                                    "minimum": 1,
                                                    "maximum": 10,
                                                    "description": "Commercial potential score from 1-10 (1=low potential, 10=high potential). Consider audience size, engagement, niche appeal, purchasing power, etc."
                                                },
                                                "revenue_streams": {
                                                    "type": "array",
                                                    "description": "Potential revenue generation methods suitable for this channel",
                                                    "items": {
                                                        "type": "string",
                                                        "description": "Revenue stream (e.g., 'sponsored content', 'affiliate marketing', 'product placements', 'brand partnerships', 'merchandise sales', 'course sales', 'consulting services')"
                                                    }
                                                },
                                                "monetization_readiness": {
                                                    "type": "string",
                                                    "description": "Assessment of readiness for monetization (e.g., 'Ready for immediate partnerships', 'Needs audience growth', 'Requires content consistency', 'Strong potential with right strategy')"
                                                }
                                            },
                                            "required": ["score", "revenue_streams", "monetization_readiness"]
                                        },
                                        "sponsorship_readiness": {
                                            "type": "object",
                                            "description": "Evaluation of the channel's readiness and suitability for brand sponsorships",
                                            "properties": {
                                                "score": {
                                                    "type": "number",
                                                    "minimum": 1,
                                                    "maximum": 10,
                                                    "description": "Sponsorship readiness score from 1-10 (1=not ready, 10=highly attractive to sponsors). Consider professionalism, audience engagement, content quality, consistency, etc."
                                                },
                                                "suitable_brands": {
                                                    "type": "array",
                                                    "description": "Types of brands that would be a good fit for sponsorship partnerships",
                                                    "items": {
                                                        "type": "string",
                                                        "description": "Brand category (e.g., 'tech companies', 'fashion brands', 'gaming companies', 'food & beverage', 'fitness brands', 'educational services', 'lifestyle products')"
                                                    }
                                                },
                                                "partnership_types": {
                                                    "type": "array",
                                                    "description": "Types of sponsorship partnerships that would work well",
                                                    "items": {
                                                        "type": "string",
                                                        "description": "Partnership type (e.g., 'product reviews', 'sponsored videos', 'brand ambassadorships', 'event partnerships', 'product placements', 'affiliate programs')"
                                                    }
                                                }
                                            },
                                            "required": ["score", "suitable_brands", "partnership_types"]
                                        },
                                        "unique_selling_points": {
                                            "type": "array",
                                            "description": "Distinctive features and strengths that set this channel apart from competitors",
                                            "items": {
                                                "type": "string",
                                                "description": "Unique selling point (e.g., 'authentic personality', 'high production quality', 'niche expertise', 'strong community engagement', 'consistent posting schedule', 'innovative content format')"
                                            }
                                        },
                                        "competitive_advantages": {
                                            "type": "array",
                                            "description": "Strategic advantages this channel has over competitors in their niche",
                                            "items": {
                                                "type": "string",
                                                "description": "Competitive advantage (e.g., 'first-mover in niche', 'established audience loyalty', 'superior content quality', 'strong SEO presence', 'cross-platform presence', 'industry connections')"
                                            }
                                        },
                                        "engagement_metrics": {
                                            "type": "object",
                                            "description": "Calculated engagement statistics based on recent video performance",
                                            "properties": {
                                                "avg_likes": {
                                                    "type": "number",
                                                    "description": "Average number of likes per video (calculated from recent videos)"
                                                },
                                                "avg_comments": {
                                                    "type": "number",
                                                    "description": "Average number of comments per video (calculated from recent videos)"
                                                },
                                                "avg_views": {
                                                    "type": "number",
                                                    "description": "Average number of views per video (calculated from recent videos)"
                                                },
                                                "engagement_rate": {
                                                    "type": "string",
                                                    "description": "Calculated engagement rate as percentage (likes + comments / views * 100). Format as 'X.X%'"
                                                }
                                            },
                                            "required": ["avg_likes", "avg_comments", "avg_views", "engagement_rate"]
                                        }
                                    },
                                    "required": [
                                        "content_category", "content_style", "target_audience",
                                        "brand_safety", "commercial_potential", "sponsorship_readiness",
                                        "unique_selling_points", "competitive_advantages", "engagement_metrics"
                                    ]
                                }
                            },
                            "required": ["channel_name", "channel_url", "language", "analysis"]
                        }
                    }
                },
                "required": ["channels"]
            }
        }
        
        try:
            response = self.groq_client.chat.completions.create(
                model=config.GROQ_MODEL,
                messages=[
                    {"role": "system", "content": "You are a YouTube channel analyst expert. Provide detailed, structured analysis in valid JSON format only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=config.GROQ_TEMPERATURE,
                max_tokens=config.GROQ_MAX_TOKENS,
                response_format={"type": "json_schema", "json_schema": json_schema}
            )
            
            result = response.choices[0].message.content
            return json.loads(result)
            
        except Exception as e:
            print(f"Error analyzing with Groq: {e}")
            return {"error": str(e), "channels": []}
    
    def process_channels_in_batches(self, batch_size: int = None):
        """Process all channels from database in batches"""
        if batch_size is None:
            batch_size = config.BATCH_SIZE
            
        # Create output directory
        os.makedirs(config.OUTPUT_DIR, exist_ok=True)
        
        # Connect to database
        conn = sqlite3.connect('all_channels.db')
        cursor = conn.cursor()
        
        # Get total count
        cursor.execute("SELECT COUNT(*) FROM channels")
        total_channels = cursor.fetchone()[0]
        print(f"Total channels to process: {total_channels}")
        
        all_results = []
        
        # Process in batches
        for offset in range(0, total_channels, batch_size):
            print(f"Processing batch {offset//batch_size + 1} (channels {offset+1}-{min(offset+batch_size, total_channels)})")
            
            # Get batch of channels
            cursor.execute("SELECT * FROM channels LIMIT ? OFFSET ?", (batch_size, offset))
            db_channels = cursor.fetchall()
            
            # Extract channel data
            channels_data = []
            for i, db_channel in enumerate(db_channels, 1):
                try:
                    print(f"  Processing {i}/{len(db_channels)}: {db_channel[1]}")
                    channel_data = self.extract_channel_data(db_channel)
                    channels_data.append(channel_data)
                    time.sleep(config.RATE_LIMIT_DELAY)  # Rate limiting
                except Exception as e:
                    print(f"❌ Error processing channel {db_channel[1]}: {e}")
                    continue
            
            if channels_data:
                # Analyze with Groq
                analysis_result = self.analyze_channels_with_groq(channels_data)
                all_results.append(analysis_result)
                
                # Save batch result
                if config.SAVE_INDIVIDUAL_BATCHES:
                    batch_filename = os.path.join(config.OUTPUT_DIR, f"analysis_batch_{offset//batch_size + 1}.json")
                    with open(batch_filename, 'w', encoding='utf-8') as f:
                        json.dump(analysis_result, f, indent=2, ensure_ascii=False)
                    print(f"Saved batch analysis to {batch_filename}")
                
                # Rate limiting between batches
                time.sleep(config.BATCH_DELAY)
        
        conn.close()
        
        # Combine all results
        combined_results = {"channels": []}
        for result in all_results:
            if "channels" in result:
                combined_results["channels"].extend(result["channels"])
        
        # Save combined results
        if config.SAVE_COMBINED_RESULTS:
            combined_filename = os.path.join(config.OUTPUT_DIR, "complete_channel_analysis.json")
            with open(combined_filename, 'w', encoding='utf-8') as f:
                json.dump(combined_results, f, indent=2, ensure_ascii=False)
        
        print(f"Analysis complete! Processed {len(combined_results['channels'])} channels")
        return combined_results

def main():
    # Get API keys from environment variables or config
    groq_api_key = os.getenv("GROQ_API_KEY") or config.GROQ_API_KEY
    youtube_api_key = os.getenv("YOUTUBE_API_KEY") or config.YOUTUBE_API_KEY
    
    if not groq_api_key:
        groq_api_key = input("Enter your Groq API key: ")
    
    if not youtube_api_key:
        youtube_api_key = input("Enter your YouTube API key: ")
    
    if not groq_api_key or not youtube_api_key:
        print("❌ Both Groq and YouTube API keys are required!")
        print("Set them in config.py or as environment variables.")
        return
    
    print(f"🚀 Starting YouTube Channel Analysis")
    print(f"📊 Batch size: {config.BATCH_SIZE}")
    print(f"🎥 Videos per channel: {config.MAX_VIDEOS_PER_CHANNEL}")
    print(f"📁 Output directory: {config.OUTPUT_DIR}")
    
    # Initialize analyzer
    analyzer = YouTubeChannelAnalyzer(groq_api_key, youtube_api_key)
    
    # Process channels
    try:
        results = analyzer.process_channels_in_batches()
        print("✅ Analysis completed successfully!")
        print(f"📈 Total channels analyzed: {len(results.get('channels', []))}")
    except Exception as e:
        print(f"❌ Error during analysis: {e}")
        raise

if __name__ == "__main__":
    main()