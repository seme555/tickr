#!/usr/bin/env python3

import os
import sys
import logging
import time
from datetime import datetime
from dotenv import load_dotenv

# Add the project root to Python path
sys.path.insert(0, '/home/joeborn/projects/evizent-core')

# Load environment variables
load_dotenv()

# Create logs directory first
os.makedirs("logs/test_with_delays", exist_ok=True)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'logs/test_with_delays/test_with_delays_{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.log'),
        logging.StreamHandler()
    ]
)

from evizent.integrations.zyte import get_responses, get_debug_stats, reset_debug_stats

def test_with_delays():
    """Test seatmap requests with delays between them"""
    
    print("Testing seatmap requests with delays...")
    
    # Test different delay strategies
    delay_strategies = [
        {"name": "No delay", "delay": 0},
        {"name": "5 second delay", "delay": 5},
        {"name": "10 second delay", "delay": 10},
        {"name": "15 second delay", "delay": 15}
    ]
    
    session_url = 'https://mlb.tickets.com/api/pvodc/v1/events/15088/tickets/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789'
    
    for strategy in delay_strategies:
        print(f"\n=== Testing: {strategy['name']} ===")
        
        # Reset debug stats for each test
        reset_debug_stats()
        
        # Test with single requests (one at a time)
        seatmap_urls = [
            'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4504/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=1',
            'https://mlb.tickets.com/api/pvodc/v1/events/seatmap/4634/availability/?pid=9518097&agency=RSXV_CONCERTS_MPV&orgId=49789&supportsVoucherRedemption=true&accessible=false&test_param=2'
        ]
        
        successful = 0
        failed = 0
        
        for i, url in enumerate(seatmap_urls):
            if i > 0 and strategy['delay'] > 0:
                print(f"Waiting {strategy['delay']} seconds before next request...")
                time.sleep(strategy['delay'])
            
            print(f"Processing request {i+1}/{len(seatmap_urls)}: {url[-20:]}...")
            
            # Process one URL at a time
            results = get_responses([url], session_url=session_url)
            
            for result_url, body in results:
                if body and len(body) > 1000:  # Good response
                    successful += 1
                    print(f"✓ SUCCESS: {result_url[-20:]}... ({len(body)} bytes)")
                else:
                    failed += 1
                    print(f"✗ FAILED: {result_url[-20:]}... ({'empty' if not body else f'{len(body)} bytes'})")
        
        # Get debug stats
        stats = get_debug_stats()
        
        success_rate = successful / len(seatmap_urls) if seatmap_urls else 0
        print(f"\nResults for {strategy['name']}:")
        print(f"Successful: {successful}/{len(seatmap_urls)} ({success_rate*100:.1f}%)")
        print(f"Session expired errors: {stats.get('session_expired_errors', 0)}")
        print(f"Other errors: {stats.get('other_errors', 0)}")
        
        # If we got any success, this strategy might be working
        if successful > 0:
            print(f"🎉 FOUND WORKING STRATEGY: {strategy['name']} - {success_rate*100:.1f}% success rate")
        
        # Don't continue testing if we found a working strategy
        if success_rate >= 0.5:  # 50% or better
            print(f"Strategy works well enough, stopping here.")
            return strategy
    
    print("\n❌ No strategy achieved good results")
    return None

if __name__ == "__main__":
    test_with_delays() 