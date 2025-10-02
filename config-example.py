# Configuration file for YouTube Channel Analyzer

# API Configuration
GROQ_API_KEY = ""  # Set your Groq API key here or use environment variable
YOUTUBE_API_KEY = ""  # Set your YouTube Data API v3 key here or use environment variable

# Processing Configuration
BATCH_SIZE = 5  # Number of channels to process in each batch (max 50 recommended)
MAX_VIDEOS_PER_CHANNEL = 5  # Number of recent videos to analyze per channel
RATE_LIMIT_DELAY = 0.1  # Delay between API calls (seconds)
BATCH_DELAY = 2  # Delay between batches (seconds)

# Output Configuration
OUTPUT_DIR = "analysis_results"  # Directory to save analysis results
SAVE_INDIVIDUAL_BATCHES = True  # Save each batch separately
SAVE_COMBINED_RESULTS = True  # Save all results in one file

# YouTube API Configuration
YOUTUBE_API_BASE_URL = "https://www.googleapis.com/youtube/v3"
YOUTUBE_API_QUOTA_LIMIT = 10000  # Daily quota limit (adjust based on your quota)

# Groq Configuration
GROQ_MODEL = "openai/gpt-oss-20b"  # Model to use for analysis
GROQ_TEMPERATURE = 0.1  # Temperature for consistent outputs
GROQ_MAX_TOKENS = 4000  # Maximum tokens per request