#!/usr/bin/env python3

import os
import sys
import logging
from datetime import datetime
from dotenv import load_dotenv

# Add the project root to Python path
sys.path.insert(0, '/home/joeborn/projects/evizent-core')

# Load environment variables
load_dotenv()

# Create logs directory first
import os
os.makedirs("logs/test_session_fix", exist_ok=True)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'logs/test_session_fix/test_session_fix_{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.log'),
        logging.StreamHandler()
    ]
)

from evizent.integrations.zyte import get_responses, get_debug_stats, reset_debug_stats

def test_session_fix():
    """Test that our session management fix works correctly"""
    
    print("Testing session management fix...")
    
    # Reset debug stats
    reset_debug_stats()
    
    # Test with a small batch of seatmap requests
    seatmap_urls = [
        'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4504/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=1',
        'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4634/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=2',
        'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4504/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=3'
    ]
    
    session_url = 'https://mlb.tickets.com/api/pvodc/v1/events/15088/tickets/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789'
    
    print(f"Testing with {len(seatmap_urls)} requests...")
    print(f"ZYTE_SESSION_LIMIT = {os.getenv('ZYTE_SESSION_LIMIT', '1')}")
    
    # Get responses
    results = get_responses(seatmap_urls, session_url=session_url)
    
    # Analyze results
    successful = 0
    failed = 0
    
    for url, body in results:
        if body and len(body) > 1000:  # Good response
            successful += 1
            print(f"✓ SUCCESS: {url[-20:]}... ({len(body)} bytes)")
        else:
            failed += 1
            print(f"✗ FAILED: {url[-20:]}... ({'empty' if not body else f'{len(body)} bytes'})")
    
    # Get debug stats
    stats = get_debug_stats()
    
    print(f"\n=== RESULTS ===")
    print(f"Successful: {successful}/{len(seatmap_urls)} ({successful/len(seatmap_urls)*100:.1f}%)")
    print(f"Failed: {failed}/{len(seatmap_urls)}")
    
    print(f"\n=== DEBUG STATS ===")
    for key, value in stats.items():
        print(f"{key}: {value}")
    
    # Success if we got at least 2/3 requests working
    success_rate = successful / len(seatmap_urls)
    if success_rate >= 0.67:
        print(f"\n🎉 TEST PASSED! Success rate: {success_rate*100:.1f}%")
        return True
    else:
        print(f"\n❌ TEST FAILED! Success rate: {success_rate*100:.1f}% (need ≥67%)")
        return False

if __name__ == "__main__":
    test_session_fix() 