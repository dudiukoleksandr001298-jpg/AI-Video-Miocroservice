# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/get_new_canva_tokens.py
# Helper script to get new Canva tokens with correct scopes

import sys
sys.path.insert(0, '.')

from config import Config
import requests
from urllib.parse import urlencode


def generate_authorization_url():
    """Generate the OAuth authorization URL"""
    
    # All required scopes for video creation
    scopes = [
        "asset:read",
        "asset:write",
        "brandtemplate:meta:read",
        "brandtemplate:content:read",
        "design:content:read",
        "design:content:write",
        "design:meta:read",
        "folder:read",
        "folder:write",
    ]
    
    params = {
        "client_id": Config.CANVA_CLIENT_ID,
        "redirect_uri": Config.CANVA_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(scopes)
    }
    
    base_url = "https://www.canva.com/api/oauth/authorize"
    auth_url = f"{base_url}?{urlencode(params)}"
    
    return auth_url, scopes


def exchange_code_for_tokens(auth_code):
    """Exchange authorization code for access and refresh tokens"""
    
    token_url = "https://api.canva.com/rest/v1/oauth/token"
    
    data = {
        "grant_type": "authorization_code",
        "code": auth_code,
        "client_id": Config.CANVA_CLIENT_ID,
        "client_secret": Config.CANVA_CLIENT_SECRET,
        "redirect_uri": Config.CANVA_REDIRECT_URI
    }
    
    try:
        response = requests.post(
            token_url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        if response.status_code == 200:
            return True, response.json()
        else:
            return False, response.json()
            
    except Exception as e:
        return False, {"error": str(e)}


def main():
    print("\n" + "="*80)
    print("CANVA OAUTH TOKEN GENERATOR")
    print("Get new tokens with all required scopes")
    print("="*80)
    
    # Generate authorization URL
    auth_url, scopes = generate_authorization_url()
    
    print("\nStep 1: Authorization URL Generated")
    print("-" * 80)
    print("\nRequired Scopes:")
    for scope in scopes:
        print(f"  ✓ {scope}")
    
    print("\n\nStep 2: Authorize Your Application")
    print("-" * 80)
    print("\nOpen this URL in your browser:")
    print(f"\n{auth_url}\n")
    print("\nThis will:")
    print("  1. Ask you to log in to Canva (if not already)")
    print("  2. Show you the scopes being requested")
    print("  3. Ask you to authorize the application")
    print("  4. Redirect to your callback URL with an authorization code")
    
    print("\n\nStep 3: Copy the Authorization Code")
    print("-" * 80)
    print("\nAfter authorizing, you'll be redirected to:")
    print(f"  {Config.CANVA_REDIRECT_URI}?code=YOUR_AUTH_CODE")
    print("\nCopy the 'code' parameter from the URL")
    
    print("\n" + "="*80)
    
    # Ask if user wants to exchange code now
    print("\n")
    choice = input("Do you have an authorization code to exchange? (y/n): ").lower()
    
    if choice == 'y':
        print("\n" + "="*80)
        print("EXCHANGE AUTHORIZATION CODE FOR TOKENS")
        print("="*80)
        
        auth_code = input("\nPaste your authorization code here: ").strip()
        
        if not auth_code:
            print("\n❌ No code provided. Exiting.")
            return
        
        print("\nExchanging code for tokens...")
        success, result = exchange_code_for_tokens(auth_code)
        
        if success:
            print("\n✓ SUCCESS! New tokens received:")
            print("-" * 80)
            
            access_token = result.get("access_token", "")
            refresh_token = result.get("refresh_token", "")
            expires_in = result.get("expires_in", 0)
            
            print(f"\nAccess Token (valid for {expires_in} seconds):")
            print(f"{access_token[:50]}...{access_token[-50:]}")
            
            print(f"\nRefresh Token:")
            print(f"{refresh_token[:50]}...{refresh_token[-50:]}")
            
            print("\n\nStep 4: Update Your .env File")
            print("-" * 80)
            print("\nAdd these to your .env file:")
            print(f'\nCANVA_ACCESS_TOKEN={access_token}')
            print(f'CANVA_REFRESH_TOKEN={refresh_token}')
            
            print("\n\nStep 5: Restart Microservice")
            print("-" * 80)
            print("\nRestart your microservice to use the new tokens:")
            print("  pkill -f 'python app.py'")
            print("  python app.py &")
            
            print("\n\nStep 6: Test")
            print("-" * 80)
            print("\nRun the test script:")
            print("  python test_token_refresh.py")
            
            print("\n" + "="*80)
            print("✓ ALL DONE!")
            print("="*80 + "\n")
            
        else:
            print("\n✗ FAILED to exchange code for tokens")
            print("-" * 80)
            print(f"\nError: {result}")
            print("\nCommon issues:")
            print("  - Authorization code already used (codes are single-use)")
            print("  - Code expired (codes expire after 10 minutes)")
            print("  - Invalid redirect_uri (must match exactly)")
            print("  - Wrong client_id or client_secret")
            
    else:
        print("\n📋 INSTRUCTIONS:")
        print("-" * 80)
        print("\n1. Open the authorization URL above in your browser")
        print("2. Authorize the application")
        print("3. Copy the 'code' parameter from the redirect URL")
        print("4. Run this script again and choose 'y' to exchange the code")
        print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user\n")
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        import traceback
        traceback.print_exc()
