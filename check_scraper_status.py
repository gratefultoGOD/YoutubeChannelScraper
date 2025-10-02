#!/usr/bin/env python3
"""
YouTube Scraper Status Checker
Monitor the progress of your scraping sessions
"""

import sqlite3
import json
import os
from datetime import datetime, timedelta
import psutil

def get_database_stats(db_name="all_channels.db"):
    """Get comprehensive database statistics"""
    try:
        conn = sqlite3.connect(db_name)
        cursor = conn.cursor()
        
        # Total channels
        cursor.execute('SELECT COUNT(*) FROM channels')
        total_channels = cursor.fetchone()[0]
        
        # Recent additions (last hour)
        cursor.execute('SELECT COUNT(*) FROM channels WHERE found_date >= datetime("now", "-1 hour")')
        recent_hour = cursor.fetchone()[0]
        
        # Recent additions (last 24 hours)
        cursor.execute('SELECT COUNT(*) FROM channels WHERE found_date >= datetime("now", "-24 hours")')
        recent_day = cursor.fetchone()[0]
        
        # Channels by source
        cursor.execute('''
            SELECT source, COUNT(*) 
            FROM channels 
            WHERE source IS NOT NULL 
            GROUP BY source 
            ORDER BY COUNT(*) DESC 
            LIMIT 10
        ''')
        sources = cursor.fetchall()
        
        # Database size
        cursor.execute('PRAGMA page_count')
        page_count = cursor.fetchone()[0]
        cursor.execute('PRAGMA page_size')
        page_size = cursor.fetchone()[0]
        db_size_mb = (page_count * page_size) / (1024 * 1024)
        
        conn.close()
        
        return {
            'total_channels': total_channels,
            'recent_hour': recent_hour,
            'recent_day': recent_day,
            'sources': sources,
            'database_size_mb': db_size_mb
        }
    except Exception as e:
        print(f"❌ Error getting database stats: {e}")
        return {}

def get_session_info(db_name="all_channels.db"):
    """Get session information"""
    try:
        conn = sqlite3.connect(db_name)
        cursor = conn.cursor()
        
        # Active sessions
        cursor.execute('''
            SELECT session_id, start_time, channels_processed, channels_saved
            FROM sessions 
            WHERE status = 'active'
            ORDER BY start_time DESC
        ''')
        active_sessions = cursor.fetchall()
        
        # Recent completed sessions
        cursor.execute('''
            SELECT session_id, start_time, end_time, channels_processed, channels_saved
            FROM sessions 
            WHERE status = 'completed'
            ORDER BY end_time DESC
            LIMIT 5
        ''')
        completed_sessions = cursor.fetchall()
        
        # Search progress
        cursor.execute('SELECT COUNT(*) FROM search_progress')
        completed_searches = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            'active_sessions': active_sessions,
            'completed_sessions': completed_sessions,
            'completed_searches': completed_searches
        }
    except Exception as e:
        print(f"❌ Error getting session info: {e}")
        return {}

def get_resume_state():
    """Get current resume state"""
    state_file = os.path.join("scraper_state", "progress.json")
    
    if os.path.exists(state_file):
        try:
            with open(state_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Error reading resume state: {e}")
    
    return None

def get_search_terms_progress():
    """Get progress on search terms"""
    try:
        # Load total search terms
        with open("extended_terms", 'r', encoding='utf-8') as f:
            content = f.read().strip()
        
        if ',' in content:
            total_terms = len([term.strip() for term in content.split(',') if term.strip()])
        else:
            total_terms = len([line.strip() for line in content.split('\n') if line.strip()])
        
        # Get completed terms from database
        conn = sqlite3.connect("all_channels.db")
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM search_progress')
        completed_terms = cursor.fetchone()[0]
        conn.close()
        
        return {
            'total_terms': total_terms,
            'completed_terms': completed_terms,
            'remaining_terms': total_terms - completed_terms,
            'progress_percentage': (completed_terms / total_terms * 100) if total_terms > 0 else 0
        }
    except Exception as e:
        print(f"⚠️ Error getting search terms progress: {e}")
        return {}

def format_time_ago(timestamp_str):
    """Format timestamp as time ago"""
    try:
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        now = datetime.now()
        diff = now - timestamp
        
        if diff.days > 0:
            return f"{diff.days} days ago"
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f"{hours} hours ago"
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f"{minutes} minutes ago"
        else:
            return "Just now"
    except:
        return "Unknown"

def show_status():
    """Show comprehensive status"""
    print("🔍 YOUTUBE SCRAPER STATUS REPORT")
    print("=" * 60)
    
    # Database stats
    db_stats = get_database_stats()
    if db_stats:
        print(f"📊 DATABASE STATISTICS:")
        print(f"  Total channels: {db_stats['total_channels']:,}")
        print(f"  Added in last hour: {db_stats['recent_hour']:,}")
        print(f"  Added in last 24h: {db_stats['recent_day']:,}")
        print(f"  Database size: {db_stats['database_size_mb']:.2f} MB")
        
        if db_stats['sources']:
            print(f"\n📈 TOP SOURCES:")
            for source, count in db_stats['sources'][:5]:
                print(f"  {source}: {count:,} channels")
    
    # Session info
    session_info = get_session_info()
    if session_info:
        print(f"\n🔄 SESSION INFORMATION:")
        
        if session_info['active_sessions']:
            print(f"  Active sessions: {len(session_info['active_sessions'])}")
            for session_id, start_time, processed, saved in session_info['active_sessions']:
                print(f"    {session_id}: {processed:,} processed, {saved:,} saved")
                print(f"      Started: {format_time_ago(start_time)}")
        else:
            print(f"  No active sessions")
        
        print(f"  Completed search terms: {session_info['completed_searches']:,}")
        
        if session_info['completed_sessions']:
            print(f"\n📋 RECENT COMPLETED SESSIONS:")
            for session_id, start_time, end_time, processed, saved in session_info['completed_sessions'][:3]:
                print(f"  {session_id}: {processed:,} processed, {saved:,} saved")
                print(f"    Duration: {format_time_ago(start_time)} - {format_time_ago(end_time)}")
    
    # Search terms progress
    search_progress = get_search_terms_progress()
    if search_progress:
        print(f"\n🎯 SEARCH TERMS PROGRESS:")
        print(f"  Total terms: {search_progress['total_terms']:,}")
        print(f"  Completed: {search_progress['completed_terms']:,}")
        print(f"  Remaining: {search_progress['remaining_terms']:,}")
        print(f"  Progress: {search_progress['progress_percentage']:.1f}%")
        
        # Progress bar
        progress = search_progress['progress_percentage']
        bar_length = 30
        filled_length = int(bar_length * progress / 100)
        bar = '█' * filled_length + '░' * (bar_length - filled_length)
        print(f"  [{bar}] {progress:.1f}%")
    
    # Resume state
    resume_state = get_resume_state()
    if resume_state:
        print(f"\n💾 RESUME STATE:")
        print(f"  Session ID: {resume_state.get('session_id', 'Unknown')}")
        print(f"  Last save: {format_time_ago(resume_state.get('last_save_time', ''))}")
        print(f"  Memory usage: {resume_state.get('memory_usage', 0):.1f} MB")
    
    # System info
    try:
        memory_info = psutil.virtual_memory()
        disk_info = psutil.disk_usage('.')
        
        print(f"\n💻 SYSTEM RESOURCES:")
        print(f"  Available RAM: {memory_info.available / 1024 / 1024 / 1024:.1f} GB")
        print(f"  RAM usage: {memory_info.percent}%")
        print(f"  Disk free: {disk_info.free / 1024 / 1024 / 1024:.1f} GB")
        print(f"  Disk usage: {disk_info.percent}%")
    except:
        pass
    
    print("=" * 60)

def show_top_channels():
    """Show top discovered channels"""
    try:
        conn = sqlite3.connect("all_channels.db")
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT url, found_date, source
            FROM channels 
            ORDER BY found_date DESC 
            LIMIT 10
        ''')
        
        recent_channels = cursor.fetchall()
        
        if recent_channels:
            print("\n🔥 RECENTLY DISCOVERED CHANNELS:")
            print("-" * 60)
            for url, found_date, source in recent_channels:
                print(f"  {url}")
                print(f"    Found: {format_time_ago(found_date)}")
                print(f"    Source: {source or 'Unknown'}")
                print()
        
        conn.close()
    except Exception as e:
        print(f"⚠️ Error getting recent channels: {e}")

def main():
    """Main status function"""
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--channels":
        show_top_channels()
    else:
        show_status()
    
    print("\n💡 Usage:")
    print("  python check_scraper_status.py          # Show status")
    print("  python check_scraper_status.py --channels  # Show recent channels")

if __name__ == "__main__":
    main()