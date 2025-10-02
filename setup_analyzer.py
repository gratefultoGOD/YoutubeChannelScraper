#!/usr/bin/env python3
"""
Setup script for YouTube Channel Analyzer
This script helps you configure API keys and install dependencies
"""

import os
import subprocess
import sys

def install_requirements():
    """Install required packages"""
    print("Installing required packages...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Requirements installed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error installing requirements: {e}")
        return False

def setup_api_keys():
    """Setup API keys"""
    print("\n🔑 API Key Setup")
    print("You need two API keys to run this analyzer:")
    print("1. Groq API Key - Get it from: https://console.groq.com/")
    print("2. YouTube Data API v3 Key - Get it from: https://console.developers.google.com/")
    
    groq_key = input("\nEnter your Groq API key (or press Enter to skip): ").strip()
    youtube_key = input("Enter your YouTube API key (or press Enter to skip): ").strip()
    
    if groq_key or youtube_key:
        # Update config.py
        with open("config.py", "r") as f:
            content = f.read()
        
        if groq_key:
            content = content.replace('GROQ_API_KEY = ""', f'GROQ_API_KEY = "{groq_key}"')
        
        if youtube_key:
            content = content.replace('YOUTUBE_API_KEY = ""', f'YOUTUBE_API_KEY = "{youtube_key}"')
        
        with open("config.py", "w") as f:
            f.write(content)
        
        print("✅ API keys saved to config.py")
    else:
        print("⚠️  No API keys provided. You can set them later in config.py or as environment variables.")

def create_output_directory():
    """Create output directory for results"""
    os.makedirs("analysis_results", exist_ok=True)
    print("✅ Output directory created: analysis_results/")

def check_database():
    """Check if database exists and has data"""
    if not os.path.exists("all_channels.db"):
        print("❌ Database file 'all_channels.db' not found!")
        print("Please make sure you have the database file in the current directory.")
        return False
    
    try:
        import sqlite3
        conn = sqlite3.connect("all_channels.db")
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM channels")
        count = cursor.fetchone()[0]
        conn.close()
        
        print(f"✅ Database found with {count} channels")
        return True
    except Exception as e:
        print(f"❌ Error reading database: {e}")
        return False

def main():
    print("🚀 YouTube Channel Analyzer Setup")
    print("=" * 40)
    
    # Check database
    if not check_database():
        return
    
    # Install requirements
    if not install_requirements():
        return
    
    # Setup API keys
    setup_api_keys()
    
    # Create output directory
    create_output_directory()
    
    print("\n🎉 Setup complete!")
    print("\nNext steps:")
    print("1. Make sure your API keys are set in config.py or as environment variables")
    print("2. Run: python youtube_channel_analyzer.py")
    print("\nEnvironment variables (alternative to config.py):")
    print("- GROQ_API_KEY=your_groq_key")
    print("- YOUTUBE_API_KEY=your_youtube_key")

if __name__ == "__main__":
    main()