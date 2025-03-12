"""
Script to set up the cache directory with proper permissions.
"""

import os
from pathlib import Path

def setup_cache():
    """Set up the cache directory with proper permissions."""
    # Get the project root directory
    project_root = Path(__file__).parent.parent
    
    # Create .cache directory if it doesn't exist
    cache_dir = project_root / '.cache'
    cache_dir.mkdir(exist_ok=True)
    
    # Set permissions (rwxr-xr-x)
    os.chmod(cache_dir, 0o755)
    
    print(f"Cache directory created/updated at: {cache_dir}")

if __name__ == "__main__":
    setup_cache() 