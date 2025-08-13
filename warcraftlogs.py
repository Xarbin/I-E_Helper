#!/usr/bin/env python3
"""
Warcraft Logs Event Extractor - Fixed Version
- Loads credentials from .env automatically
- Filters out wipes by default
- Correctly maps character names to sourceIDs
"""

import requests
import csv
import json
import re
import time
import os
from datetime import datetime
from pathlib import Path
from collections import defaultdict
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class WarcraftLogsAPI:
    def __init__(self, client_id, client_secret):
        self.client_id = client_id
        self.client_secret = client_secret
        self.access_token = None
        self.api_url = "https://www.warcraftlogs.com/api/v2/client"
        
    def get_token(self):
        """Get OAuth token"""
        print("\n🔐 Getting access token...")
        response = requests.post(
            "https://www.warcraftlogs.com/oauth/token",
            auth=(self.client_id, self.client_secret),
            data={'grant_type': 'client_credentials'}
        )
        if response.status_code != 200:
            raise Exception(f"Failed to get token: {response.text}")
        self.access_token = response.json()['access_token']
        print("✅ Got access token successfully!")
        
    def query(self, query_str, variables=None):
        """Run GraphQL query"""
        if not self.access_token:
            self.get_token()
            
        response = requests.post(
            self.api_url,
            headers={'Authorization': f'Bearer {self.access_token}'},
            json={'query': query_str, 'variables': variables or {}}
        )
        
        data = response.json()
        if 'errors' in data:
            raise Exception(f"Query error: {data['errors']}")
        return data['data']

def update_env_file(key, value):
    """Update or add a key-value pair in the .env file"""
    env_path = Path('.env')
    lines = []
    key_found = False
    
    # Read existing .env if it exists
    if env_path.exists():
        with open(env_path, 'r') as f:
            for line in f:
                if line.strip().startswith(f"{key}="):
                    lines.append(f"{key}={value}\n")
                    key_found = True
                else:
                    lines.append(line)
    
    # Add the key if it wasn't found
    if not key_found:
        lines.append(f"{key}={value}\n")
    
    # Write back to .env
    with open(env_path, 'w') as f:
        f.writelines(lines)
    
    # Reload environment variables
    load_dotenv(override=True)

def get_credentials():
    """Get API credentials from environment or user"""
    print("\n" + "=" * 60)
    print("STEP 1: API CREDENTIALS")
    print("=" * 60)
    
    # Try to load from environment first
    client_id = os.getenv('WARCRAFTLOGS_CLIENT_ID')
    client_secret = os.getenv('WARCRAFTLOGS_CLIENT_SECRET')
    
    if client_id and client_secret:
        print("✅ Loaded credentials from .env file")
        return client_id, client_secret
    
    # If not in env, ask user
    print("\n⚠️  No credentials found in .env file")
    print("Enter your Warcraft Logs API credentials:")
    print("(Get them from: https://www.warcraftlogs.com/api/clients)")
    print()
    
    client_id = input("Client ID: ").strip()
    client_secret = input("Client Secret: ").strip()
    
    # Option to save
    save = input("\nSave credentials to .env file for next time? (y/n): ").strip().lower()
    if save == 'y':
        update_env_file('WARCRAFTLOGS_CLIENT_ID', client_id)
        update_env_file('WARCRAFTLOGS_CLIENT_SECRET', client_secret)
        print("✅ Credentials saved to .env file")
    
    return client_id, client_secret

def get_report_url():
    """Get and parse Warcraft Logs URL"""
    print("\n" + "=" * 60)
    print("STEP 2: WARCRAFT LOGS URL")
    print("=" * 60)
    
    # Check for saved URL in environment
    saved_url = os.getenv('WARCRAFTLOGS_DEFAULT_URL')
    url = None
    
    if saved_url:
        print(f"📌 Found saved URL in .env:")
        print(f"   {saved_url}")
        print()
        use_saved = input("Use this URL? (y/n) [y]: ").strip().lower()
        
        if use_saved != 'n':
            url = saved_url
        else:
            print("\nEnter a new Warcraft Logs URL:")
            print("Examples:")
            print("  • https://www.warcraftlogs.com/reports/ABC123")
            print("  • https://www.warcraftlogs.com/reports/ABC123#fight=5")
            print()
            url = input("URL: ").strip()
            
            # Ask if they want to update the saved URL
            update_saved = input("\nUpdate saved URL in .env? (y/n): ").strip().lower()
            if update_saved == 'y':
                update_env_file('WARCRAFTLOGS_DEFAULT_URL', url)
                print("✅ Updated saved URL")
    else:
        print("Enter the Warcraft Logs URL:")
        print("Examples:")
        print("  • https://www.warcraftlogs.com/reports/ABC123")
        print("  • https://www.warcraftlogs.com/reports/ABC123#fight=5")
        print()
        url = input("URL: ").strip()
        
        # Ask if they want to save this URL
        save_url = input("\nSave this URL for future use? (y/n): ").strip().lower()
        if save_url == 'y':
            update_env_file('WARCRAFTLOGS_DEFAULT_URL', url)
            print("✅ URL saved to .env")
    
    # Parse the URL
    report_match = re.search(r'/reports/([a-zA-Z0-9]+)', url)
    if not report_match:
        raise ValueError("Invalid URL - cannot find report code")
    
    report_code = report_match.group(1)
    fight_id = None
    
    if '#' in url:
        fight_match = re.search(r'fight=(\d+)', url)
        if fight_match:
            fight_id = int(fight_match.group(1))
    
    print(f"\n📊 Parsed from URL:")
    print(f"  • Report Code: {report_code}")
    if fight_id:
        print(f"  • Fight ID: {fight_id}")
    
    return report_code, fight_id

def select_fight(api, report_code, preselected_fight_id=None):
    """Get fight selection from user"""
    print("\n" + "=" * 60)
    print("STEP 3: SELECT FIGHT")
    print("=" * 60)
    
    # Get all fights
    query = """
    query($code: String!) {
        reportData {
            report(code: $code) {
                title
                fights {
                    id
                    name
                    startTime
                    endTime
                    encounterID
                    difficulty
                    kill
                    fightPercentage
                }
            }
        }
    }
    """
    
    result = api.query(query, {'code': report_code})
    report = result['reportData']['report']
    all_fights = report['fights']
    
    if not all_fights:
        raise ValueError("No fights found in this report")
    
    print(f"\n📋 Report: {report['title']}")
    
    # Filter to show only kills by default
    kill_fights = [f for f in all_fights if f.get('kill')]
    wipe_fights = [f for f in all_fights if not f.get('kill')]
    
    # Show kills by default
    fights_to_show = kill_fights if kill_fights else all_fights
    
    if kill_fights:
        print(f"Found {len(kill_fights)} successful kills (hiding {len(wipe_fights)} wipes)")
        print("Type 'w' to show wipes, or enter a fight number:\n")
    else:
        print(f"No kills found, showing all {len(all_fights)} attempts:\n")
        fights_to_show = all_fights
    
    # If a fight was preselected from URL
    if preselected_fight_id:
        selected_fight = next((f for f in all_fights if f['id'] == preselected_fight_id), None)
        if selected_fight:
            status = "✅ Kill" if selected_fight.get('kill') else f"❌ Wipe ({selected_fight.get('fightPercentage', 0)}%)"
            print(f"Pre-selected from URL: Fight #{preselected_fight_id} - {selected_fight['name']} [{status}]")
            use_preselected = input("\nUse this fight? (y/n) [y]: ").strip().lower()
            if use_preselected != 'n':
                return selected_fight, report
    
    # List fights
    show_wipes = False
    while True:
        current_fights = all_fights if show_wipes else fights_to_show
        
        for i, fight in enumerate(current_fights, 1):
            status = "✅ Kill" if fight.get('kill') else f"❌ Wipe ({fight.get('fightPercentage', 0)}%)"
            duration = (fight['endTime'] - fight['startTime']) / 1000
            print(f"{i:3}. {fight['name']:<30} [{status}] ({duration:.1f}s) - Fight ID: {fight['id']}")
        
        print()
        choice = input("Select fight number (or 'w' to show wipes): ").strip()
        
        if choice.lower() == 'w':
            show_wipes = not show_wipes
            print(f"\n{'Showing all fights (including wipes)' if show_wipes else 'Showing kills only'}\n")
            continue
            
        try:
            fight_idx = int(choice) - 1
            if 0 <= fight_idx < len(current_fights):
                return current_fights[fight_idx], report
            else:
                print("Invalid selection. Please enter a number from the list.")
        except ValueError:
            print("Please enter a valid number or 'w' to toggle wipes.")

def get_character_mapping(api, report_code, fight):
    """Get the correct sourceID mapping for characters by sampling events"""
    print("\n🔍 Discovering character IDs from events...")
    
    # Fetch a sample of events to get the actual sourceIDs
    query = """
    query($code: String!, $start: Float!, $end: Float!) {
        reportData {
            report(code: $code) {
                events(
                    startTime: $start
                    endTime: $end
                    dataType: All
                    limit: 5000
                ) {
                    data
                }
                masterData {
                    actors {
                        id
                        name
                        type
                        subType
                        server
                    }
                }
            }
        }
    }
    """
    
    variables = {
        'code': report_code,
        'start': fight['startTime'],
        'end': min(fight['startTime'] + 30000, fight['endTime'])  # First 30 seconds
    }
    
    result = api.query(query, variables)
    
    # Get actor list
    actors = result['reportData']['report']['masterData']['actors']
    actor_dict = {a['id']: a for a in actors}
    
    events_data = result['reportData']['report']['events']['data']
    if not events_data:
        return {}, actors
    
    if isinstance(events_data, str):
        events = json.loads(events_data)
    else:
        events = events_data
    
    # Map sourceIDs to names
    source_to_name = {}
    name_to_sources = defaultdict(set)
    
    for event in events:
        if 'sourceID' in event:
            source_id = event['sourceID']
            # Check if this sourceID is in our actors list (handle both int and string keys)
            if source_id in actor_dict or str(source_id) in actor_dict:
                actor = actor_dict.get(source_id) or actor_dict.get(str(source_id))
                if actor and actor.get('type') == 'Player':
                    source_to_name[source_id] = actor['name']
                    name_to_sources[actor['name']].add(source_id)
    
    # If we didn't find mappings this way, try sourceIsFriendly events
    if not source_to_name:
        for event in events:
            if 'sourceID' in event and event.get('sourceIsFriendly'):
                source_id = event['sourceID']
                # Try to find the name from the resources
                if 'resources' in event:
                    for resource in event['resources']:
                        if resource.get('type') == 0:  # Type 0 is usually the actor
                            # This is a workaround - we need to match by other means
                            pass
    
    print(f"   Found {len(source_to_name)} player character IDs in events")
    
    return source_to_name, actors

def select_character(api, report_code, fight):
    """Get character selection from user with proper sourceID mapping"""
    print("\n" + "=" * 60)
    print("STEP 4: SELECT CHARACTER")
    print("=" * 60)
    
    # Get the character mapping
    source_to_name, actors = get_character_mapping(api, report_code, fight)
    
    # Get player actors
    players = [a for a in actors if a['type'] == 'Player']
    players.sort(key=lambda x: x['name'])
    
    print(f"\nFound {len(players)} players in report")
    if source_to_name:
        print(f"Identified {len(source_to_name)} players with events in this fight\n")
    else:
        print("⚠️  Could not map character IDs from events - will try actor IDs\n")
    
    # Create a reverse mapping
    name_to_id = {}
    for source_id, name in source_to_name.items():
        name_to_id[name.lower()] = source_id
    
    # Also add actor IDs as fallback
    for player in players:
        if player['name'].lower() not in name_to_id:
            name_to_id[player['name'].lower()] = player['id']
    
    # List options
    print("0. 📊 ALL EVENTS (no character filter - large file!)")
    
    for i, player in enumerate(players, 1):
        spec = f" - {player['subType']}" if player.get('subType') else ""
        server = f" ({player['server']})" if player.get('server') else ""
        
        # Check if this player has events
        has_events = player['name'] in source_to_name.values()
        indicator = "✓" if has_events else "?"
        
        print(f"{i:2}. [{indicator}] {player['name']}{spec}{server}")
    
    print("\n[✓] = Confirmed events | [?] = May not have events")
    
    print()
    while True:
        choice = input("Select character number (0 for all): ").strip()
        try:
            choice_idx = int(choice)
            if choice_idx == 0:
                confirm = input("\n⚠️  Getting ALL events can create a very large file. Continue? (y/n): ").strip().lower()
                if confirm == 'y':
                    return None, None
            elif 1 <= choice_idx <= len(players):
                player = players[choice_idx - 1]
                # Get the correct sourceID
                source_id = name_to_id.get(player['name'].lower(), player['id'])
                print(f"   Using source ID: {source_id} for {player['name']}")
                return source_id, player['name']
            else:
                print("Invalid selection. Please enter a number from the list.")
        except ValueError:
            # Try to match by name
            search_name = choice.lower()
            matches = [(p, name_to_id.get(p['name'].lower(), p['id'])) 
                      for p in players if search_name in p['name'].lower()]
            if len(matches) == 1:
                player, source_id = matches[0]
                print(f"   Using source ID: {source_id} for {player['name']}")
                return source_id, player['name']
            elif len(matches) > 1:
                print(f"Multiple matches found for '{choice}'. Please be more specific or use the number.")
            else:
                print(f"No player found matching '{choice}'. Please use the number from the list.")

def select_event_type():
    """Get event type selection from user"""
    print("\n" + "=" * 60)
    print("STEP 5: SELECT EVENT TYPE")
    print("=" * 60)
    
    event_types = [
        ("All", "All events (comprehensive but large)"),
        ("DamageDone", "Damage dealt by the character"),
        ("DamageTaken", "Damage received by the character"),
        ("Healing", "Healing done"),
        ("Casts", "Spell casts and abilities used"),
        ("Deaths", "Death events"),
        ("Interrupts", "Interrupt events"),
        ("Dispels", "Dispel events"),
        ("Resources", "Resource changes (mana, energy, etc.)"),
        ("Summons", "Pet/summon events"),
        ("Debuffs", "Debuffs applied"),
        ("Buffs", "Buffs applied")
    ]
    
    print("Available event types:\n")
    for i, (code, desc) in enumerate(event_types, 1):
        print(f"{i:2}. {code:<15} - {desc}")
    
    print()
    while True:
        choice = input("Select event type number [1 for All]: ").strip()
        if not choice:
            return "All"
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(event_types):
                return event_types[idx][0]
            else:
                print("Invalid selection. Please enter a number from the list.")
        except ValueError:
            print("Please enter a valid number.")

def fetch_events(api, report_code, fight, source_id, event_type):
    """Fetch all events with progress indicator"""
    print("\n" + "=" * 60)
    print("STEP 6: FETCHING EVENTS")
    print("=" * 60)
    
    all_events = []
    next_time = fight['startTime']
    page = 0
    
    print(f"\n📥 Fetching {event_type} events for: {fight['name']}")
    if source_id:
        print(f"   Filtering by source ID: {source_id}")
    print()
    
    while next_time:
        page += 1
        print(f"  📄 Fetching page {page}...", end="")
        
        
        filter_expr = ''
        manual_filter_needed = source_id is not None
        
        query = f"""
        query($code: String!, $start: Float!, $end: Float!, $filter: String) {{
            reportData {{
                report(code: $code) {{
                    events(
                        startTime: $start
                        endTime: $end
                        dataType: {event_type}
                        limit: 10000
                        filterExpression: $filter
                    ) {{
                        data
                        nextPageTimestamp
                    }}
                }}
            }}
        }}
        """
        
        variables = {
            'code': report_code,
            'start': next_time,
            'end': fight['endTime']
        }
        if filter_expr:
            variables['filter'] = filter_expr
        
        result = api.query(query, variables)
        events_data = result['reportData']['report']['events']
        
        if events_data['data']:
            if isinstance(events_data['data'], str):
                events = json.loads(events_data['data'])
            else:
                events = events_data['data']
            
            if events:  # Only extend if we got events
                all_events.extend(events)
                print(f" got {len(events)} events (total: {len(all_events)})")
                
                # Try to get next page timestamp
                next_time = events_data.get('nextPageTimestamp')
                
                # FALLBACK: If no nextPageTimestamp but we got max events, 
                # use the last event's timestamp + 1ms
                if not next_time and len(events) >= 9999:  # Near limit
                    last_timestamp = events[-1].get('timestamp')
                    if last_timestamp and last_timestamp < fight['endTime']:
                        next_time = last_timestamp + 1
                        print(f"\n  DEBUG: Using manual pagination, next time: {next_time}")
            else:
                print(" got empty events array")
                next_time = None
        else:
            print(" no more events")
            next_time = None
        
        # Safety check to prevent infinite loops
        if page > 50:  # Max 50 pages
            print("\n  WARNING: Reached max pages limit")
            break
            
        time.sleep(0.1)  # Rate limiting
    
    # If no events found with the filter, try without filtering
    if not all_events and source_id:
        print("\n⚠️  No events found with source filter. Trying alternative approach...")
        
        # Get all events and filter manually
        next_time = fight['startTime']
        unfiltered_events = []
        
        while next_time:
            query = f"""
            query($code: String!, $start: Float!, $end: Float!) {{
                reportData {{
                    report(code: $code) {{
                        events(
                            startTime: $start
                            endTime: $end
                            dataType: {event_type}
                            limit: 1000
                        ) {{
                            data
                            nextPageTimestamp
                        }}
                    }}
                }}
            }}
            """
            
            variables = {
                'code': report_code,
                'start': next_time,
                'end': min(next_time + 30000, fight['endTime'])  # Smaller chunks
            }
            
            result = api.query(query, variables)
            events_data = result['reportData']['report']['events']
            
            if events_data['data']:
                if isinstance(events_data['data'], str):
                    events = json.loads(events_data['data'])
                else:
                    events = events_data['data']
                for event in events:
                    if event.get('sourceID') == source_id or event.get('targetID') == source_id:
                        unfiltered_events.append(event)
            
            next_time = events_data.get('nextPageTimestamp')
            if not next_time or len(unfiltered_events) > 100:  # Stop if we have some data
                break
        
        if unfiltered_events:
            print(f"   Found {len(unfiltered_events)} events with manual filtering")
            all_events = unfiltered_events
    
    if source_id and manual_filter_needed:
        print(f"\n  Filtering {len(all_events)} events for sourceID {source_id}...")
        filtered = []
        for event in all_events:
            if event.get('sourceID') == source_id or event.get('targetID') == source_id:
                filtered.append(event)
        print(f"  Found {len(filtered)} events for this character")
        return filtered
    
    return all_events

def save_events(events, report_code, fight, character_name, event_type):
    """Save events to CSV with user options"""
    print("\n" + "=" * 60)
    print("STEP 7: SAVE TO FILE")
    print("=" * 60)
    
    if not events:
        print("❌ No events to save!")
        print("\nPossible reasons:")
        print("  • Character didn't participate in this fight")
        print("  • Character name doesn't match exactly")
        print("  • Try selecting 'All events' instead of filtering by character")
        return None
    
    # Generate default filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    char_part = f"_{character_name}" if character_name else "_all"
    default_filename = f"warcraftlogs_{report_code}_fight{fight['id']}{char_part}_{event_type}_{timestamp}.csv"
    
    print(f"\n📁 Default filename: {default_filename}")
    custom = input("Use custom filename? (y/n) [n]: ").strip().lower()
    
    if custom == 'y':
        filename = input("Enter filename (with .csv): ").strip()
        if not filename.endswith('.csv'):
            filename += '.csv'
    else:
        filename = default_filename
    
    # Get all unique fields
    fields = set()
    for event in events:
        fields.update(event.keys())
    fieldnames = sorted(fields)
    
    # Write CSV
    print(f"\n💾 Writing {len(events)} events to file...")
    
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for event in events:
            row = event.copy()
            # Convert complex objects to JSON strings
            for key, val in row.items():
                if isinstance(val, (dict, list)):
                    row[key] = json.dumps(val)
            writer.writerow(row)
    
    file_size = Path(filename).stat().st_size / 1024 / 1024  # Size in MB
    print(f"\n✅ SUCCESS! Saved {len(events)} events")
    print(f"📄 File: {filename}")
    print(f"📊 Size: {file_size:.2f} MB")
    
    return filename

def main():
    """Main interactive flow"""
    print("\n" + "=" * 60)
    print(" WARCRAFT LOGS EVENT EXTRACTOR")
    print("=" * 60)
    
    # Show what's configured in .env
    has_creds = os.getenv('WARCRAFTLOGS_CLIENT_ID') and os.getenv('WARCRAFTLOGS_CLIENT_SECRET')
    has_url = os.getenv('WARCRAFTLOGS_DEFAULT_URL')
    
    if has_creds or has_url:
        print("\n📋 Environment Configuration:")
        if has_creds:
            print("  ✅ API credentials loaded")
        if has_url:
            print(f"  ✅ Default URL saved")
    
    try:
        # Step 1: Get credentials (auto-loads from .env)
        client_id, client_secret = get_credentials()
        api = WarcraftLogsAPI(client_id, client_secret)
        
        # Step 2: Get URL
        report_code, fight_id = get_report_url()
        
        # Step 3: Select fight (auto-filters wipes)
        fight, report = select_fight(api, report_code, fight_id)
        print(f"\n✅ Selected: {fight['name']} (Fight #{fight['id']})")
        
        # Step 4: Select character (with proper ID mapping)
        source_id, character_name = select_character(api, report_code, fight)
        if character_name:
            print(f"\n✅ Selected: {character_name}")
        else:
            print(f"\n✅ Selected: All characters")
        
        # Step 5: Select event type
        event_type = select_event_type()
        print(f"\n✅ Selected: {event_type} events")
        
        # Step 6: Fetch events
        events = fetch_events(api, report_code, fight, source_id, event_type)
        
        # Step 7: Save to file
        filename = save_events(events, report_code, fight, character_name, event_type)
        
        if filename:
            print("\n" + "=" * 60)
            print(" COMPLETED SUCCESSFULLY!")
            print("=" * 60)
            
            # Ask if user wants to process another
            print()
            another = input("Process another log? (y/n): ").strip().lower()
            if another == 'y':
                main()  # Recursive call for another run
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Cancelled by user")
        return 1
    except Exception as e:
        print(f"\n\n❌ ERROR: {e}")
        print("\nTroubleshooting:")
        if "does not exist" in str(e):
            print("  • Make sure the report URL is correct")
            print("  • Check that the report is public")
        elif "invalid_client" in str(e):
            print("  • Your API credentials may be incorrect")
            print("  • Try creating new credentials at https://www.warcraftlogs.com/api/clients")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())