import os
from datetime import timedelta

# Redis configuration
REDIS_HOST = os.environ.get('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))
REDIS_DB = int(os.environ.get('REDIS_DB', 0))
# Generate a strong password in production and set it in environment variables
REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD', None)  # Set REDIS_PASSWORD in production

# Cache configuration
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': f'redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'PASSWORD': REDIS_PASSWORD,
            'SOCKET_CONNECT_TIMEOUT': 5,  # seconds
            'SOCKET_TIMEOUT': 5,  # seconds
            'IGNORE_EXCEPTIONS': True,  # Prevents Redis from crashing the app if it's down
            'SOCKET_KEEPALIVE': True,  # Enable TCP keepalive
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'SERIALIZER': 'django_redis.serializers.json.JSONSerializer',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 100,
                'retry_on_timeout': True,
                'socket_keepalive': True,
                'socket_keepalive_options': {
                    'tcp_keepalive': 60,  # Enable TCP keepalive every 60 seconds
                }
            },
        },
        'KEY_PREFIX': 'django_',
        'TIMEOUT': 60 * 60 * 24 * 7,  # 1 week default timeout
    },
    'sessions': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': f'redis://{REDIS_HOST}:{REDIS_PORT}/1',  # Using DB 1 for sessions
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'PASSWORD': REDIS_PASSWORD,
        },
        'KEY_PREFIX': 'session_',
    },
    'ratelimit': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': f'redis://{REDIS_HOST}:{REDIS_PORT}/2',  # Using DB 2 for rate limiting
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'PASSWORD': REDIS_PASSWORD,
        },
        'KEY_PREFIX': 'ratelimit_',
    },
}

# Session configuration with enhanced security
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'sessions'
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30  # 30 days
SESSION_COOKIE_SECURE = True  # Only send cookie over HTTPS
SESSION_COOKIE_HTTPONLY = True  # Prevent JavaScript access to session cookie
SESSION_COOKIE_SAMESITE = 'Lax'  # CSRF protection
SESSION_SAVE_EVERY_REQUEST = True  # Extend session on each request

# Redis key expiration settings (in seconds)
SESSION_REDIS_EXPIRE = 60 * 60 * 24 * 30  # 30 days
RATELIMIT_REDIS_EXPIRE = 60 * 60  # 1 hour for rate limit counters
CACHE_REDIS_EXPIRE = 60 * 60 * 24  # 1 day for regular cache

# Redis security settings
REDIS_SECURITY_CONFIG = {
    'rename_commands': {
        'FLUSHALL': 'RENAMED_FLUSHALL',  # Rename dangerous commands
        'FLUSHDB': 'RENAMED_FLUSHDB',
        'CONFIG': 'RENAMED_CONFIG',
        'SHUTDOWN': 'RENAMED_SHUTDOWN',
    },
    'protected_mode': 'yes',  # Only allow protected mode connections
    'bind': '127.0.0.1',  # Only listen on localhost
    'requirepass': REDIS_PASSWORD,  # Require authentication
    'maxmemory-policy': 'allkeys-lru',  # Memory management
    'maxmemory-samples': 5,  # Number of samples for LRU eviction
}

# Rate limiting configuration
RATELIMIT_USE_CACHE = 'ratelimit'
RATELIMIT_CACHE_PREFIX = 'rl_'
RATELIMIT_ENABLE = True

# Default rate limits (requests per minute)
RATE_LIMITS = {
    'anon': '100/m',  # 100 requests per minute for anonymous users
    'user': '1000/m',  # 1000 requests per minute for authenticated users
    'sensitive': '10/m',  # 10 requests per minute for sensitive endpoints
}
