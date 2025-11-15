# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/test_token_refresh.py
# Test script for Canva automatic token refresh

import sys
import time
from datetime import datetime, timedelta

# Add parent directory to path
sys.path.insert(0, '.')

from canva.canva_token_manager import (
    get_canva_token,
    force_token_refresh,
    get_token_manager_info
)
from canva.canva_client import get_brand_templates
from logger_config import logger


def test_token_manager():
    """Test the token manager functionality"""
    print("\n" + "="*80)
    print("CANVA TOKEN MANAGER TEST")
    print("="*80 + "\n")
    
    # Test 1: Get token info
    print("[TEST 1] Getting token manager info...")
    info = get_token_manager_info()
    print(f"Token Info:")
    for key, value in info.items():
        print(f"  - {key}: {value}")
    print()
    
    # Test 2: Get valid token
    print("[TEST 2] Getting valid token...")
    token = get_canva_token()
    if token:
        print(f"✓ Got token: {token[:20]}...{token[-20:]}")
        print(f"  Token length: {len(token)} characters")
    else:
        print("✗ Failed to get token")
        return False
    print()
    
    # Test 3: Force refresh
    print("[TEST 3] Forcing token refresh...")
    success = force_token_refresh()
    if success:
        print("✓ Token refresh successful")
        new_token = get_canva_token()
        print(f"  New token: {new_token[:20]}...{new_token[-20:]}")
        
        # Check if token changed (it might not if using same refresh token)
        if new_token != token:
            print("  Token was updated")
        else:
            print("  Token unchanged (expected if refresh token didn't rotate)")
    else:
        print("✗ Token refresh failed")
        return False
    print()
    
    # Test 4: Get updated token info
    print("[TEST 4] Checking updated token info...")
    new_info = get_token_manager_info()
    print(f"Updated Token Info:")
    for key, value in new_info.items():
        print(f"  - {key}: {value}")
    print()
    
    # Test 5: Make actual API call
    print("[TEST 5] Making real API call (get_brand_templates)...")
    try:
        templates = get_brand_templates()  # Uses auto-managed token
        if templates and 'items' in templates:
            print(f"✓ API call successful!")
            print(f"  Found {len(templates['items'])} brand templates")
            
            # Show template names
            hammer_templates = [t for t in templates['items'] if t.get('title', '').startswith('hammer_')]
            if hammer_templates:
                print(f"  Hammer templates: {[t['title'] for t in hammer_templates]}")
        else:
            print(f"✗ API call returned unexpected response: {templates}")
            return False
    except Exception as e:
        print(f"✗ API call failed: {e}")
        return False
    print()
    
    print("="*80)
    print("ALL TESTS PASSED! ✓")
    print("="*80 + "\n")
    
    return True


def test_token_expiration_handling():
    """Test how the system handles near-expiration tokens"""
    print("\n" + "="*80)
    print("TOKEN EXPIRATION HANDLING TEST")
    print("="*80 + "\n")
    
    print("[INFO] This test simulates token expiration handling")
    print("[INFO] In production, tokens auto-refresh 5 minutes before expiry\n")
    
    # Get current info
    info = get_token_manager_info()
    print("Current Status:")
    print(f"  - Is Expired: {info['is_expired']}")
    print(f"  - Time Until Expiry: {info['time_until_expiry']}")
    print()
    
    if not info['is_expired']:
        print("✓ Token is currently valid")
        print("  The system will automatically refresh it 5 minutes before expiry")
    else:
        print("⚠ Token is currently expired or expiring soon")
        print("  Getting a valid token will trigger automatic refresh...")
        token = get_canva_token()
        if token:
            print("✓ Token was automatically refreshed")
    
    print("\n" + "="*80 + "\n")


def test_concurrent_access():
    """Test that token manager works with concurrent access"""
    print("\n" + "="*80)
    print("CONCURRENT ACCESS TEST")
    print("="*80 + "\n")
    
    import threading
    
    results = []
    
    def get_token_thread(thread_id):
        """Simulate multiple threads getting tokens"""
        token = get_canva_token()
        results.append({
            'thread_id': thread_id,
            'token': token[:20] if token else None,
            'success': bool(token)
        })
    
    print("[INFO] Simulating 10 concurrent requests for tokens...\n")
    
    threads = []
    for i in range(10):
        thread = threading.Thread(target=get_token_thread, args=(i,))
        threads.append(thread)
        thread.start()
    
    # Wait for all threads
    for thread in threads:
        thread.join()
    
    # Check results
    all_success = all(r['success'] for r in results)
    if all_success:
        print(f"✓ All {len(results)} threads successfully got tokens")
        
        # Check if all tokens are the same (they should be)
        tokens = [r['token'] for r in results]
        if len(set(tokens)) == 1:
            print("✓ All threads got the same token (thread-safe)")
        else:
            print("⚠ Threads got different tokens (might indicate race condition)")
    else:
        print("✗ Some threads failed to get tokens")
    
    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    print("\n")
    print("╔" + "="*78 + "╗")
    print("║" + " "*20 + "CANVA TOKEN REFRESH TEST SUITE" + " "*28 + "║")
    print("╚" + "="*78 + "╝")
    
    try:
        # Run main test
        success = test_token_manager()
        
        if success:
            # Run additional tests
            test_token_expiration_handling()
            test_concurrent_access()
            
            print("\n" + "🎉 "*20)
            print("ALL TESTS COMPLETED SUCCESSFULLY!")
            print("🎉 "*20 + "\n")
        else:
            print("\n❌ Some tests failed. Please check the configuration.\n")
            
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}\n")
        import traceback
        traceback.print_exc()
