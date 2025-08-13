#!/usr/bin/env python3
"""
Fix and test environment variable loading
"""

import os
import requests
from pathlib import Path

print("=" * 50)
print("FIXING ENVIRONMENT VARIABLE LOADING")
print("=" * 50)

# Method 1: Try loading with python-dotenv
print("\n1. Trying python-dotenv:")
try:
    from dotenv import load_dotenv
    
    # Force reload with explicit path
    env_path = Path('.') / '.env'
    load_result = load_dotenv(dotenv_path=env_path, override=True, encoding='utf-8')
    print(f"   load_dotenv result: {load_result}")
    
    CLIENT_ID = os.getenv('WARCRAFTLOGS_CLIENT_ID')
    CLIENT_SECRET = os.getenv('WARCRAFTLOGS_CLIENT_SECRET')
    
    print(f"   CLIENT_ID loaded: {'✅ Yes' if CLIENT_ID else '❌ No'}")
    print(f"   CLIENT_SECRET loaded: {'✅ Yes' if CLIENT_SECRET else '❌ No'}")
    
except ImportError:
    print("   ❌ python-dotenv not installed")
    CLIENT_ID = None
    CLIENT_SECRET = None

# Method 2: Manual parsing (fallback)
if not CLIENT_ID or not CLIENT_SECRET:
    print("\n2. Manual .env file parsing:")
    
    if os.path.exists('.env'):
        print("   Reading .env file directly...")
        
        try:
            # Try different encodings
            for encoding in ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']:
                try:
                    with open('.env', 'r', encoding=encoding) as f:
                        content = f.read()
                        print(f"   ✅ Successfully read with {encoding} encoding")
                        
                        # Parse the content
                        for line in content.splitlines():
                            line = line.strip()
                            if line and not line.startswith('#'):
                                if '=' in line:
                                    key, value = line.split('=', 1)
                                    key = key.strip()
                                    value = value.strip()
                                    
                                    # Remove quotes if present
                                    if value.startswith('"') and value.endswith('"'):
                                        value = value[1:-1]
                                    elif value.startswith("'") and value.endswith("'"):
                                        value = value[1:-1]
                                    
                                    if key == 'WARCRAFTLOGS_CLIENT_ID':
                                        CLIENT_ID = value
                                        print(f"   Found CLIENT_ID: {CLIENT_ID[:8]}...")
                                    elif key == 'WARCRAFTLOGS_CLIENT_SECRET':
                                        CLIENT_SECRET = value
                                        print(f"   Found CLIENT_SECRET: {CLIENT_SECRET[:8]}...")
                        break
                except UnicodeDecodeError:
                    continue
                    
        except Exception as e:
            print(f"   ❌ Error reading .env: {e}")
    else:
        print("   ❌ .env file not found")

# Method 3: Hardcode as last resort (using your actual values)
if not CLIENT_ID or not CLIENT_SECRET:
    print("\n3. Using hardcoded values as fallback:")
    CLIENT_ID = "9f9fd79f-3df3-41e3-8ce1-43ff99ef6ff6"
    CLIENT_SECRET = "U3CoQPNGob9dWe2H8qqc4LY16FpFTO6MVi5VlRsq"
    print("   ✅ Using provided credentials directly")

# Test authentication
print("\n4. Testing authentication:")
if CLIENT_ID and CLIENT_SECRET:
    print(f"   CLIENT_ID: {CLIENT_ID}")
    print(f"   CLIENT_SECRET: {CLIENT_SECRET[:10]}...")
    print("   Attempting OAuth request...")
    
    try:
        response = requests.post(
            "https://www.warcraftlogs.com/oauth/token",
            auth=(CLIENT_ID, CLIENT_SECRET),
            data={'grant_type': 'client_credentials'},
            timeout=10
        )
        
        print(f"   Response status: {response.status_code}")
        
        if response.status_code == 200:
            token_data = response.json()
            print("   ✅ SUCCESS! Authentication worked!")
            print(f"   Access token: {token_data['access_token'][:30]}...")
            
            # Save working credentials to a new .env file
            print("\n5. Creating new .env.working file with correct format:")
            with open('.env.working', 'w', encoding='utf-8') as f:
                f.write(f"WARCRAFTLOGS_CLIENT_ID={CLIENT_ID}\n")
                f.write(f"WARCRAFTLOGS_CLIENT_SECRET={CLIENT_SECRET}\n")
            print("   ✅ Created .env.working - rename this to .env")
            
        else:
            print(f"   ❌ Authentication failed!")
            print(f"   Error: {response.text}")
            
            if "invalid_client" in response.text:
                print("\n   These credentials are not valid!")
                print("   Please:")
                print("   1. Go to https://www.warcraftlogs.com/api/clients")
                print("   2. Create a NEW client")
                print("   3. Copy the new credentials")
                
    except Exception as e:
        print(f"   ❌ Request error: {e}")
else:
    print("   ❌ No credentials available")

print("\n" + "=" * 50)
print("SUMMARY:")
print("=" * 50)

if CLIENT_ID and CLIENT_SECRET:
    print("Credentials were found. Check the authentication test above.")
    print("\nTo fix your scripts, either:")
    print("1. Rename .env.working to .env (if authentication succeeded)")
    print("2. Or add these lines to your Python scripts after imports:")
    print(f'   CLIENT_ID = "{CLIENT_ID}"')
    print(f'   CLIENT_SECRET = "{CLIENT_SECRET}"')
else:
    print("❌ Could not load credentials")
    print("Create a new .env file with your credentials")