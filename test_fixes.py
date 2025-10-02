import youtube_vlog_scraper_v2

scraper = youtube_vlog_scraper_v2.YouTubeChannelScraperV2()

print("Testing subscriber count validation:")
test_counts = ['1.2M', '500K', '1,234,567', '0026', '000', '12', '50000', 'subscribers']
for count in test_counts:
    valid = scraper.is_valid_subscriber_count(count)
    status = "✓ Valid" if valid else "✗ Invalid"
    print(f"{count}: {status}")

print("\nTesting URL normalization:")
test_urls = [
    'https://www.youtube.com/c/TestChannel',
    'https://www.youtube.com/user/TestUser', 
    'https://www.youtube.com/@TestHandle',
    'https://www.youtube.com/channel/UC123456789'
]
for url in test_urls:
    normalized = scraper.normalize_channel_url(url)
    print(f"{url} -> {normalized}")

print("\n✓ All tests completed successfully!")