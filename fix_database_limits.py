import sqlite3

def remove_database_limits():
    """Remove any limits from the database and ensure unlimited capacity"""
    
    # Connect to the database
    conn = sqlite3.connect('vlog_channels.db')
    cursor = conn.cursor()
    
    print("Checking current database...")
    
    # Check current record count
    cursor.execute('SELECT COUNT(*) FROM channels')
    current_count = cursor.fetchone()[0]
    print(f"Current records: {current_count}")
    
    # Remove any potential limits and optimize for unlimited growth
    print("Removing limits and optimizing database...")
    
    # Set maximum database size to SQLite's theoretical limit
    cursor.execute('PRAGMA max_page_count = 1073741823')  # ~281TB max size
    
    # Optimize for performance with large datasets
    cursor.execute('PRAGMA journal_mode = WAL')
    cursor.execute('PRAGMA synchronous = NORMAL')
    cursor.execute('PRAGMA cache_size = 10000')
    cursor.execute('PRAGMA temp_store = memory')
    
    # Check if there are any constraints that might limit growth
    cursor.execute('PRAGMA table_info(channels)')
    table_info = cursor.fetchall()
    print("Table structure:", table_info)
    
    # Verify no artificial limits
    cursor.execute('PRAGMA max_page_count')
    max_pages = cursor.fetchone()[0]
    cursor.execute('PRAGMA page_size')
    page_size = cursor.fetchone()[0]
    max_size_gb = (max_pages * page_size) / (1024**3)
    
    print(f"Database max capacity: {max_size_gb:.0f} GB")
    print("Database is now configured for unlimited growth!")
    
    # Test that we can add more records
    print("Testing database write capability...")
    try:
        cursor.execute('''
            INSERT OR IGNORE INTO channels (name, url, subscribers, description)
            VALUES (?, ?, ?, ?)
        ''', ("Test Channel", "https://youtube.com/test", "1K", "Test description"))
        
        cursor.execute('SELECT COUNT(*) FROM channels')
        new_count = cursor.fetchone()[0]
        
        if new_count > current_count:
            print("✓ Database can accept new records")
            # Remove the test record
            cursor.execute('DELETE FROM channels WHERE name = "Test Channel"')
        else:
            print("✓ Test record already exists (database working)")
            
    except Exception as e:
        print(f"✗ Database write test failed: {e}")
    
    conn.commit()
    conn.close()
    
    print("\nDatabase is ready for unlimited channel collection!")

if __name__ == "__main__":
    remove_database_limits()