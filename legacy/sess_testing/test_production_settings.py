#!/usr/bin/env python3

import os
import sys
import logging
from datetime import datetime
from dotenv import load_dotenv

# Add the project root to Python path
sys.path.insert(0, '/home/joeborn/projects/evizent-core')

# Load environment variables (this will use the .env file)
load_dotenv()

# Create logs directory first
os.makedirs("logs/test_production_settings", exist_ok=True)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'logs/test_production_settings/test_production_settings_{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.log'),
        logging.StreamHandler()
    ]
)

from evizent.integrations.zyte import get_responses, get_debug_stats, reset_debug_stats

def test_production_settings():
    """Test that production settings work correctly"""
    
    print("Testing with production settings from .env file...")
    print(f"ZYTE_SESSION_LIMIT = {os.getenv('ZYTE_SESSION_LIMIT', 'not set')}")
    print(f"SEATMAP_BATCH_SIZE = {os.getenv('SEATMAP_BATCH_SIZE', 'not set')}")
    
    # Reset debug stats
    reset_debug_stats()
    
    # Test with a batch of 3 seatmap requests (matching production batch size)
    seatmap_urls = [
        'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4504/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=1',
        'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4634/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=2',
        'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4504/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=3'
    ]
    
    session_url = 'https://mlb.tickets.com/api/pvodc/v1/events/15088/tickets/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789'
    
    print(f"\nTesting with {len(seatmap_urls)} requests using production settings...")
    
    # Get responses using production configuration
    results = get_responses(seatmap_urls, session_url=session_url)
    
    # Analyze results
    successful = 0
    failed = 0
    
    for url, body in results:
        if body and len(body) > 1000:  # Good response
            successful += 1
            print(f"✓ SUCCESS: {url[-30:]}... ({len(body)} bytes)")
        else:
            failed += 1
            print(f"✗ FAILED: {url[-30:]}... ({'empty' if not body else f'{len(body)} bytes'})")
    
    # Get debug stats
    stats = get_debug_stats()
    
    print(f"\n=== RESULTS ===")
    print(f"Successful: {successful}/{len(seatmap_urls)} ({successful/len(seatmap_urls)*100:.1f}%)")
    print(f"Failed: {failed}/{len(seatmap_urls)}")
    
    print(f"\n=== DEBUG STATS ===")
    for key, value in stats.items():
        print(f"{key}: {value}")
    
    # Success if we got at least 2/3 requests working (67% success rate)
    success_rate = successful / len(seatmap_urls)
    if success_rate >= 0.67:
        print(f"\n🎉 PRODUCTION SETTINGS WORK! Success rate: {success_rate*100:.1f}%")
        print("This confirms that your production system is correctly configured.")
        return True
    else:
        print(f"\n❌ Production settings need adjustment. Success rate: {success_rate*100:.1f}% (need ≥67%)")
        return False

if __name__ == "__main__":
    test_production_settings() 