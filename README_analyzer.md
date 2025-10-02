# YouTube Channel Analyzer

A comprehensive Python script that analyzes YouTube channels from your database using the YouTube Data API and Groq AI for detailed insights.

## Features

- 📊 Analyzes channels from `all_channels.db` database
- 🎥 Retrieves latest 5 videos per channel with engagement metrics
- 🤖 Uses Groq AI for detailed content analysis
- 📦 Processes channels in configurable batches (default: 50)
- 💾 Saves results in structured JSON format
- ⚡ Rate limiting and error handling

## Analysis Output

For each channel, the analyzer provides:

1. **Content Categorization & Style**
2. **Target Audience Demographics**
3. **Brand Safety & Commercial Potential**
4. **Sponsorship Readiness & Suitable Brand Types**
5. **Unique Selling Points & Competitive Advantages**
6. **Engagement Metrics Analysis**

## Setup

### 1. Install Dependencies

```bash
python setup_analyzer.py
```

Or manually:
```bash
pip install -r requirements.txt
```

### 2. Get API Keys

You need two API keys:

- **Groq API Key**: Get from [Groq Console](https://console.groq.com/)
- **YouTube Data API v3 Key**: Get from [Google Cloud Console](https://console.developers.google.com/)

### 3. Configure API Keys

Option A: Set in `config.py`
```python
GROQ_API_KEY = "your_groq_api_key_here"
YOUTUBE_API_KEY = "your_youtube_api_key_here"
```

Option B: Set as environment variables
```bash
export GROQ_API_KEY="your_groq_api_key_here"
export YOUTUBE_API_KEY="your_youtube_api_key_here"
```

## Usage

### Basic Usage
```bash
python youtube_channel_analyzer.py
```

### Configuration

Edit `config.py` to customize:

```python
BATCH_SIZE = 50  # Channels per batch
MAX_VIDEOS_PER_CHANNEL = 5  # Videos to analyze per channel
RATE_LIMIT_DELAY = 0.1  # Delay between API calls
BATCH_DELAY = 2  # Delay between batches
```

## Output Files

The analyzer creates:

- `analysis_results/analysis_batch_N.json` - Individual batch results
- `analysis_results/complete_channel_analysis.json` - Combined results

### Sample Output Structure

```json
{
  "channels": [
    {
      "channel_name": "Example Channel",
      "channel_url": "https://youtube.com/channel/...",
      "analysis": {
        "content_category": "Lifestyle/Vlog",
        "content_style": "Casual, authentic, personal",
        "target_audience": {
          "age_range": "18-34",
          "gender": "Mixed, slight female skew",
          "interests": ["lifestyle", "travel", "fashion"],
          "demographics": "Urban millennials and Gen Z"
        },
        "brand_safety": {
          "score": 8,
          "concerns": [],
          "suitability": "High - family-friendly content"
        },
        "commercial_potential": {
          "score": 7,
          "revenue_streams": ["sponsorships", "affiliate marketing"],
          "monetization_readiness": "Ready for brand partnerships"
        },
        "sponsorship_readiness": {
          "score": 8,
          "suitable_brands": ["fashion", "lifestyle", "tech"],
          "partnership_types": ["product placement", "dedicated videos"]
        },
        "unique_selling_points": ["authentic personality", "high engagement"],
        "competitive_advantages": ["consistent posting", "strong community"],
        "engagement_metrics": {
          "avg_likes": 1250,
          "avg_comments": 89,
          "avg_views": 15000,
          "engagement_rate": "8.9%"
        }
      }
    }
  ]
}
```

## Rate Limits & Quotas

- **YouTube API**: 10,000 units/day (default quota)
- **Groq API**: Check your plan limits
- Built-in rate limiting to prevent quota exhaustion

## Troubleshooting

### Common Issues

1. **"Channel ID not found"**
   - Some YouTube URLs may not be parseable
   - The script handles various URL formats but some custom URLs might fail

2. **"Quota exceeded"**
   - Reduce `BATCH_SIZE` or `MAX_VIDEOS_PER_CHANNEL`
   - Increase `RATE_LIMIT_DELAY`

3. **"Groq API error"**
   - Check your API key and quota
   - Reduce batch size if hitting token limits

### Database Requirements

Ensure your `all_channels.db` has the expected schema:
```sql
CREATE TABLE channels (
    id INTEGER PRIMARY KEY,
    name TEXT,
    url TEXT,
    subscribers TEXT,
    description TEXT,
    found_date TIMESTAMP
);
```

## Performance Tips

- Start with smaller batches (10-20) to test
- Monitor your API quotas
- Use environment variables for API keys in production
- The script automatically handles rate limiting

## Support

For issues or questions:
1. Check the console output for detailed error messages
2. Verify your API keys are valid
3. Ensure your database file exists and has data
4. Check your internet connection for API calls