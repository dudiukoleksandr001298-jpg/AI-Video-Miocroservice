# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/test_canva_scopes.py
# Test which Canva API endpoints are accessible with current token

import sys
sys.path.insert(0, '.')

from canva.canva_token_manager import get_canva_token
from config import Config
import requests


def test_endpoint(name, url, method="GET", data=None):
    """Test if an endpoint is accessible"""
    token = get_canva_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers)
        else:
            response = requests.post(url, headers=headers, json=data)
        
        status = response.status_code
        
        if status == 200:
            return "✓ ACCESSIBLE", response.json()
        elif status == 403:
            result = response.json()
            if result.get('code') == 'missing_scope':
                missing = result.get('message', '')
                return f"✗ MISSING SCOPE: {missing}", None
            return "✗ FORBIDDEN", result
        elif status == 401:
            return "✗ UNAUTHORIZED (token issue)", None
        else:
            return f"✗ ERROR ({status})", response.json()
            
    except Exception as e:
        return f"✗ EXCEPTION: {str(e)}", None


def main():
    print("\n" + "="*80)
    print("CANVA TOKEN SCOPE DIAGNOSTIC")
    print("="*80)
    print(f"\nTesting with token from: {Config.CANVA_BASE_URL}")
    print()
    
    base_url = Config.CANVA_BASE_URL
    
    # Test various endpoints
    tests = [
        ("User Profile", f"{base_url}/users/me", "GET"),
        ("Brand Templates", f"{base_url}/brand-templates", "GET"),
        ("Folders", f"{base_url}/folders", "GET"),
        ("Designs", f"{base_url}/designs", "GET"),
        ("Assets", f"{base_url}/assets", "GET"),
    ]
    
    print("Testing Canva API Endpoints:")
    print("-" * 80)
    
    accessible = []
    restricted = []
    
    for name, url, method in tests:
        status, data = test_endpoint(name, url, method)
        print(f"\n{name}:")
        print(f"  {status}")
        
        if "ACCESSIBLE" in status:
            accessible.append(name)
            if data and isinstance(data, dict):
                # Show some data
                if 'items' in data:
                    print(f"  Found {len(data['items'])} items")
                elif 'user' in data:
                    print(f"  User ID: {data['user'].get('id', 'N/A')}")
        else:
            restricted.append((name, status))
    
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    
    if accessible:
        print(f"\n✓ Accessible Endpoints ({len(accessible)}):")
        for name in accessible:
            print(f"  - {name}")
    
    if restricted:
        print(f"\n✗ Restricted Endpoints ({len(restricted)}):")
        for name, reason in restricted:
            print(f"  - {name}")
            print(f"    {reason}")
    
    print("\n" + "="*80)
    
    if not accessible:
        print("\n⚠️  NO ENDPOINTS ACCESSIBLE")
        print("\nYour token may have very limited scopes.")
        print("You need to re-authorize your Canva OAuth app with proper scopes.")
        print("\nRequired scopes for video creation:")
        print("  - brandtemplate:meta:read")
        print("  - brandtemplate:content:read")
        print("  - asset:read")
        print("  - asset:write")
        print("  - design:content:read")
        print("  - design:content:write")
        print("  - design:meta:read")
    else:
        print("\n✓ Your token works for some endpoints!")
        print("\nTo access brand templates, you need these additional scopes:")
        print("  - brandtemplate:meta:read")
        print("  - brandtemplate:content:read")
    
    print("\n" + "="*80)
    print()


if __name__ == "__main__":
    main()
