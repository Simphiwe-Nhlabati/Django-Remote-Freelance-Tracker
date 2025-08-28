#!/usr/bin/env python3
"""
Redis Management Script

This script provides utilities to manage Redis operations including:
- Starting/stopping Redis server
- Flushing caches
- Viewing Redis info
- Managing Redis keys
"""

import os
import sys
import subprocess
import redis
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Redis connection settings
REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', None)
REDIS_DB = int(os.getenv('REDIS_DB', 0))


class RedisManager:
    """RedisManager class for managing Redis operations."""
    def __init__(self):
        """Initialize Redis connection"""
        self.redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_DB,
            password=REDIS_PASSWORD,
            decode_responses=True,
            socket_timeout=5,
            socket_connect_timeout=5,
            retry_on_timeout=True
        )
        
    def test_connection(self):
        """Test Redis connection"""
        try:
            return self.redis_client.ping()
        except redis.ConnectionError as e:
            print(f"Error connecting to Redis: {e}")
            return False
    
    def get_info(self):
        """Get Redis server information"""
        try:
            return self.redis_client.info()
        except redis.RedisError as e:
            print(f"Error getting Redis info: {e}")
            return {}
    
    def flush_all(self, pattern=None):
        """Flush all or matching keys"""
        try:
            if pattern:
                keys = self.redis_client.keys(pattern)
                if keys:
                    self.redis_client.delete(*keys)
                    print(f"Deleted {len(keys)} keys matching pattern: {pattern}")
                else:
                    print(f"No keys found matching pattern: {pattern}")
            else:
                self.redis_client.flushdb()
                print("Flushed the current database")
            return True
        except redis.RedisError as e:
            print(f"Error flushing Redis: {e}")
            return False
    
    def list_keys(self, pattern='*'):
        """List all keys matching a pattern"""
        try:
            return self.redis_client.keys(pattern)
        except redis.RedisError as e:
            print(f"Error listing keys: {e}")
            return []


def print_help():
    """Print help information"""
    print("""
Redis Management Script

Usage:
  python manage_redis.py [command] [options]

Commands:
  test        Test Redis connection
  info        Show Redis server information
  flush       Flush all keys (use with caution!)
  flush:keys  Flush keys matching a pattern (e.g., 'django_*')
  list        List all keys
  list:keys   List keys matching a pattern
  help        Show this help message
    """)


def main():
    if len(sys.argv) < 2 or sys.argv[1] == 'help':
        print_help()
        return

    manager = RedisManager()
    
    if not manager.test_connection():
        print("Failed to connect to Redis. Check your connection settings.")
        return

    command = sys.argv[1].lower()
    
    if command == 'test':
        print("Testing Redis connection...")
        if manager.test_connection():
            print("✅ Redis connection successful!")
        else:
            print("❌ Redis connection failed!")
    
    elif command == 'info':
        print("\nRedis Server Information:")
        info = manager.get_info()
        for key, value in info.items():
            if isinstance(value, dict):
                print(f"\n{key}:")
                for k, v in value.items():
                    print(f"  {k}: {v}")
            else:
                print(f"{key}: {value}")
    
    elif command == 'flush':
        if len(sys.argv) > 2 and sys.argv[2] == '--confirm':
            print("Flushing all keys...")
            manager.flush_all()
        else:
            print("⚠️  WARNING: This will delete ALL keys in the current database!")
            print("Run with '--confirm' to proceed.")
    
    elif command == 'flush:keys' and len(sys.argv) > 2:
        pattern = sys.argv[2]
        print(f"Flushing keys matching pattern: {pattern}")
        manager.flush_all(pattern)
    
    elif command == 'list':
        keys = manager.list_keys()
        print(f"\nFound {len(keys)} keys:")
        for key in keys:
            print(f"- {key}")
    
    elif command == 'list:keys' and len(sys.argv) > 2:
        pattern = sys.argv[2]
        keys = manager.list_keys(pattern)
        print(f"\nFound {len(keys)} keys matching '{pattern}':")
        for key in keys:
            print(f"- {key}")
    
    else:
        print(f"Unknown command: {command}")
        print_help()

if __name__ == "__main__":
    main()
