# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/get_canva_tokens_pkce.py
# PKCE-compatible token generator for Canva OAuth

import sys
sys.path.insert(0, '.')

from config import Config
import requests
import secrets
import hashlib
import base64
from urllib.parse import urlencode, parse_qs, urlparse


def generate_pkce_pair():
    """Generate PKCE code verifier and code challenge"""
    # Generate code verifier (43-128 characters)
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
    
    # Generate code challenge (SHA256 hash of verifier)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode('utf-8')).digest()
    ).decode('utf-8').rstrip('=')
    
    return code_verifier, code_challenge


def generate_authorization_url_with_pkce():
    """Generate the OAuth authorization URL with PKCE"""
    
    # Generate PKCE pair
    code_verifier, code_challenge = generate_pkce_pair()
    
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
        "comment:read",
        "comment:write",
        "design:permission:read",
        "design:permission:write",
        "profile:read",
        "app:read",
        "app:write",
        "folder:permission:read",
        "folder:permission:write"
    ]
    
    params = {
        "client_id": Config.CANVA_CLIENT_ID,
        "redirect_uri": Config.CANVA_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(scopes),
        "code_challenge": code_challenge,
        "code_challenge_method": "S256"
    }
    
    base_url = "https://www.canva.com/api/oauth/authorize"
    auth_url = f"{base_url}?{urlencode(params)}"
    
    return auth_url, scopes, code_verifier, code_challenge


def exchange_code_for_tokens_with_pkce(auth_code, code_verifier):
    """Exchange authorization code for access and refresh tokens (with PKCE)"""
    
    token_url = "https://api.canva.com/rest/v1/oauth/token"
    
    data = {
        "grant_type": "authorization_code",
        "code": auth_code,
        "client_id": Config.CANVA_CLIENT_ID,
        "client_secret": Config.CANVA_CLIENT_SECRET,
        "redirect_uri": Config.CANVA_REDIRECT_URI,
        "code_verifier": code_verifier  # Include PKCE verifier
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


def extract_code_from_url(full_url):
    """Extract authorization code from the redirect URL"""
    try:
        parsed = urlparse(full_url)
        params = parse_qs(parsed.query)
        code = params.get('code', [None])[0]
        return code
    except:
        return None


def main():
    print("\n" + "="*80)
    print("CANVA TOKEN GENERATOR (PKCE Version)")
    print("Secure OAuth flow with PKCE support")
    print("="*80)
    
    print("\n📋 Current Configuration:")
    print(f"   Client ID: {Config.CANVA_CLIENT_ID}")
    print(f"   Redirect URI: {Config.CANVA_REDIRECT_URI}")
    
    print("\n" + "="*80)
    print("STEP 1: GENERATING PKCE PARAMETERS")
    print("="*80)
    
    auth_url, scopes, code_verifier, code_challenge = generate_authorization_url_with_pkce()
    
    print("\n✓ PKCE parameters generated:")
    print(f"   Code Verifier: {code_verifier[:30]}...{code_verifier[-10:]}")
    print(f"   Code Challenge: {code_challenge[:30]}...{code_challenge[-10:]}")
    
    print("\n📋 Requesting these scopes:")
    for i, scope in enumerate(scopes, 1):
        print(f"   {i}. {scope}")
    
    print("\n" + "="*80)
    print("STEP 2: AUTHORIZE YOUR APPLICATION")
    print("="*80)
    
    print("\n📋 Copy and open this URL in your browser:")
    print("-" * 80)
    print(f"\n{auth_url}\n")
    print("-" * 80)
    
    print("\n🔍 What will happen:")
    print("  1. You'll be asked to log in to Canva (if not already logged in)")
    print("  2. Canva will show you the list of permissions being requested")
    print("  3. Click 'Authorize' or 'Allow' to approve")
    print("  4. You'll be redirected to a URL that looks like:")
    print(f"     {Config.CANVA_REDIRECT_URI}?code=ABC123XYZ...")
    print("  5. ⚠️  The page might show an error - THAT'S OK!")
    print("     We only need the 'code' from the URL")
    
    print("\n" + "="*80)
    print("STEP 3: COPY THE AUTHORIZATION CODE")
    print("="*80)
    
    print("\n📋 After authorizing, you'll see a URL like:")
    print(f"   {Config.CANVA_REDIRECT_URI}?code=ABC123XYZ456...")
    print("\n⚠️  IMPORTANT:")
    print("   • The page might say 'Error' or 'Not Found' - ignore that!")
    print("   • Look at the URL in your browser's address bar")
    print("   • Copy EVERYTHING after '?code=' until the next '&' or end of URL")
    
    print("\n" + "="*80)
    print("STEP 4: PASTE THE CODE HERE")
    print("="*80)
    
    print("\n")
    
    # Option 1: Paste full URL (easier)
    print("Option 1 (Easier): Paste the ENTIRE redirect URL")
    full_url = input("Paste entire URL here: ").strip()
    
    auth_code = None
    
    if full_url:
        # Try to extract code from URL
        auth_code = extract_code_from_url(full_url)
        
        if not auth_code:
            print("\n⚠️  Couldn't extract code from URL. Let's try manually...")
            auth_code = input("\nOption 2: Paste just the CODE (after ?code=): ").strip()
    else:
        auth_code = input("\nOption 2: Paste just the CODE (after ?code=): ").strip()
    
    if not auth_code:
        print("\n❌ No authorization code provided. Exiting.")
        print("\nTo try again, run: python get_canva_tokens_pkce.py")
        return
    
    print("\n" + "="*80)
    print("STEP 5: EXCHANGING CODE FOR TOKENS (with PKCE)")
    print("="*80)
    
    print(f"\n🔄 Exchanging authorization code for tokens...")
    print(f"   Code: {auth_code[:20]}...{auth_code[-20:] if len(auth_code) > 40 else ''}")
    print(f"   Using PKCE verifier for security")
    
    success, result = exchange_code_for_tokens_with_pkce(auth_code, code_verifier)
    
    if success:
        print("\n" + "="*80)
        print("✅ SUCCESS! TOKENS RECEIVED!")
        print("="*80)
        
        access_token = result.get("access_token", "")
        refresh_token = result.get("refresh_token", "")
        expires_in = result.get("expires_in", 0)
        
        print(f"\n✓ Access Token received (valid for {expires_in} seconds / {expires_in/3600:.1f} hours)")
        print(f"  {access_token[:50]}...{access_token[-30:]}")
        
        print(f"\n✓ Refresh Token received")
        print(f"  {refresh_token[:50]}...{refresh_token[-30:]}")
        
        print("\n" + "="*80)
        print("STEP 6: UPDATE YOUR .ENV FILE")
        print("="*80)
        
        print("\n📝 Copy these lines and paste them into your .env file:")
        print("-" * 80)
        print(f"\nCANVA_ACCESS_TOKEN={access_token}")
        print(f"CANVA_REFRESH_TOKEN={refresh_token}")
        print("\n" + "-" * 80)
        
        print("\n💾 Location of .env file:")
        print("   ai-video-microservice/.env")
        
        print("\n📋 What to do:")
        print("   1. Open ai-video-microservice/.env in a text editor")
        print("   2. Find the lines with CANVA_ACCESS_TOKEN and CANVA_REFRESH_TOKEN")
        print("   3. Replace them with the new values above")
        print("   4. Save the file")
        
        print("\n" + "="*80)
        print("STEP 7: RESTART YOUR MICROSERVICE")
        print("="*80)
        
        print("\n🔄 Run these commands:")
        print("   pkill -f 'python app.py'")
        print("   python app.py &")
        
        print("\n" + "="*80)
        print("STEP 8: TEST THE NEW TOKENS")
        print("="*80)
        
        print("\n✅ Run the test suite:")
        print("   python test_token_refresh.py")
        
        print("\n📊 You should now see:")
        print("   ✓ ALL TESTS PASSED!")
        print("   ✓ API call successful!")
        print("   ✓ Found X brand templates")
        
        print("\n" + "="*80)
        print("🎉 ALL DONE!")
        print("="*80)
        
        print("\n✅ Your token refresh system is now fully operational!")
        print("✅ Tokens will be automatically refreshed every 4 hours")
        print("✅ PKCE provides additional security")
        print("✅ You'll never need to do this again!")
        
        print("\n" + "="*80 + "\n")
        
    else:
        print("\n" + "="*80)
        print("❌ FAILED TO EXCHANGE CODE FOR TOKENS")
        print("="*80)
        
        error = result.get('error', 'Unknown error')
        error_desc = result.get('error_description', 'No description')
        
        print(f"\n❌ Error: {error}")
        print(f"   Description: {error_desc}")
        
        print("\n🔍 Common Issues:")
        print("-" * 80)
        
        if 'invalid_grant' in str(result).lower():
            print("\n1. ⚠️  Authorization Code Already Used")
            print("   • Authorization codes can only be used ONCE")
            print("   • Solution: Go back to Step 2 and get a NEW code")
            
        if 'expired' in str(result).lower():
            print("\n2. ⏰ Authorization Code Expired")
            print("   • Codes expire after 10 minutes")
            print("   • Solution: Go back to Step 2 and get a NEW code")
            
        print("\n3. 🔧 Check Your Configuration")
        print("   • Verify CANVA_CLIENT_ID in .env")
        print("   • Verify CANVA_CLIENT_SECRET in .env")
        print("   • Verify CANVA_REDIRECT_URI matches Canva app settings")
        
        print("\n4. 🌐 Canva App Settings")
        print("   • Go to: https://www.canva.com/developers/apps")
        print("   • Check your app's redirect URI matches .env")
        print("   • Ensure all required scopes are enabled")
        
        print("\n📋 To try again:")
        print("   python get_canva_tokens_pkce.py")
        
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
