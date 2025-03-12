import os
import hashlib
from urllib.parse import urlsplit
from diskcache import Cache
from pathlib import Path
import logging

ONE_MINUTE = 60
ONE_HOUR = 60 * ONE_MINUTE
TEN_MINUTES = 10 * ONE_MINUTE
FIFTEEN_MINUTES = 15 * ONE_MINUTE
FIVE_MINUTES = 5 * ONE_MINUTE

# Create cache directory if it doesn't exist
CACHE_DIR = Path(".cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Initialize cache
cache = Cache(directory=str(CACHE_DIR))

### Fixtures


def get_from_cache(url: str):
    if os.getenv("CACHE_DISABLED"):
        return None
    if os.getenv("CACHE_LOCAL"):
        path = get_path(url)
        if os.path.exists(path):
            with open(path) as f:
                return f.read()
    return cache.get(url)


def save_to_cache(url: str, content: str):
    """
    Save content to cache with the URL as the key.
    
    Args:
        url: The URL used as the cache key
        content: The content to cache
    """
    try:
        cache.set(url, content, expire=FIFTEEN_MINUTES)
        logging.debug(f"Cached response for {url}")
    except Exception as e:
        logging.error(f"Error caching response for {url}: {str(e)}")
        # Ensure cache directory exists
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        # Try again
        cache.set(url, content, expire=FIFTEEN_MINUTES)


def get_path(url: str):
    hsh = hashlib.md5(url.encode()).hexdigest()
    name = urlsplit(url).path.strip("/").split("/")[-1]
    return f".cache/fixtures/{name}-{hsh}.txt"
