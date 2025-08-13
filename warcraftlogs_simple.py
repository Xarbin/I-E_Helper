import requests
import csv
import json
import re
import time
from datetime import datetime
import os
from dotenv import load_dotenv
load_dotenv()
# ============ CONFIGURATION ============
CLIENT_ID = os.getenv('WARCRAFTLOGS_CLIENT_ID')
CLIENT_SECRET = os.getenv('WARCRAFTLOGS_CLIENT_SECRET')

# Example URL to process
WARCRAFTLOGS_URL = "https://www.warcraftlogs.com/reports/ABC123#fight=5&source=12"

# Character name (leave empty to use source ID from URL or get all)
CHARACTER_NAME = "Yourcharacter"

# Event type: All, DamageDone, DamageTaken, Healing, Casts, Deaths, Interrupts, Dispels, Resources
EVENT_TYPE = "All"

# Output file name (leave empty for auto-generated name)
OUTPUT_FILE = ""
# =======================================

class WarcraftLogsAPI:
    def __init__(self):
        self.access_token = None
        self.api_url = "https://www.warcraftlogs.com/api/v2/client"
        
    def get_token(self):
        """Get OAuth token"""
        response = requests.post(
            "https://www.warcraftlogs.com/oauth/token",
            auth=(CLIENT_ID, CLIENT_SECRET),
            data={'grant_type': 'client_credentials'}
        )
        if response.status_code != 200:
            raise Exception(f"Failed to get token: {response.text}")
        self.access_token = response.json()['access_token']
        print("✓ Got access token")
        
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

def parse_url(url):
    """Extract report code and fight ID from URL"""
    report_match = re.search(r'/reports/([a-zA-Z0-9]+)', url)
    if not report_match:
        raise ValueError("Invalid URL - cannot find report code")
    
    report_code = report_match.group(1)
    fight_id = None
    source_id = None
    
    if '#' in url:
        # Parse fight ID
        fight_match = re.search(r'fight=(\d+)', url)
        if fight_match:
            fight_id = int(fight_match.group(1))
        
        # Parse source ID
        source_match = re.search(r'source=(\d+)', url)
        if source_match:
            source_id = int(source_match.group(1))
    
    return report_code, fight_id, source_id

def get_events(api, report_code, fight_id, character_name=None, source_id=None):
    """Fetch all events for a character in a fight"""
    
    # Get fight info
    query = """
    query($code: String!, $fightID: [Int!]) {
        reportData {
            report(code: $code) {
                title
                fights(fightIDs: $fightID) {
                    id
                    name
                    startTime
                    endTime
                }
                masterData {
                    actors {
                        id
                        name
                        type
                    }
                }
            }
        }
    }
    """
    
    variables = {'code': report_code}
    if fight_id:
        variables['fightID'] = [fight_id]
    
    result = api.query(query, variables)
    report = result['reportData']['report']
    
    if not report['fights']:
        raise ValueError("No fights found")
    
    fight = report['fights'][0]
    actors = report['masterData']['actors']
    
    # Find character's source ID if needed
    if character_name and not source_id:
        player_actors = [a for a in actors if a['type'] == 'Player']
        actor = next((a for a in player_actors if a['name'].lower() == character_name.lower()), None)
        
        if not actor:
            players = [a['name'] for a in player_actors]
            raise ValueError(f"Character '{character_name}' not found. Available: {', '.join(players)}")
        
        source_id = actor['id']
        print(f"✓ Found {character_name} (ID: {source_id})")
    
    # Fetch events with pagination
    all_events = []
    next_time = fight['startTime']
    
    print(f"✓ Fetching {EVENT_TYPE} events for: {fight['name']}")
    
    while next_time:
        filter_expr = f'source.id = {source_id} OR target.id = {source_id}' if source_id else ''
        
        query = f"""
        query($code: String!, $start: Float!, $end: Float!, $filter: String) {{
            reportData {{
                report(code: $code) {{
                    events(
                        startTime: $start
                        endTime: $end
                        dataType: {EVENT_TYPE}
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
            events = json.loads(events_data['data'])
            all_events.extend(events)
            print(f"  → Got {len(events)} events (total: {len(all_events)})")
        
        next_time = events_data.get('nextPageTimestamp')
        time.sleep(0.1)  # Rate limiting
    
    return all_events, report['title'], fight

def save_to_csv(events, filename, report_title, fight_info):
    """Save events to CSV file"""
    if not events:
        print("⚠ No events to save")
        return
    
    # Get all unique fields
    fields = set()
    for event in events:
        fields.update(event.keys())
    
    fieldnames = ['report_title', 'fight_name', 'fight_id'] + sorted(fields)
    
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for event in events:
            row = {
                'report_title': report_title,
                'fight_name': fight_info['name'],
                'fight_id': fight_info['id']
            }
            row.update(event)
            
            # Convert complex objects to JSON strings
            for key, val in row.items():
                if isinstance(val, (dict, list)):
                    row[key] = json.dumps(val)
            
            writer.writerow(row)
    
    print(f"✅ Saved {len(events)} events to: {filename}")

def main():
    """Main execution"""
    print("=" * 50)
    print("WARCRAFT LOGS EVENT EXTRACTOR")
    print("=" * 50)
    
    # Parse URL
    report_code, fight_id, source_id = parse_url(WARCRAFTLOGS_URL)
    print(f"Report: {report_code}, Fight: {fight_id}, Source: {source_id}")
    
    # Initialize API
    api = WarcraftLogsAPI()
    
    try:
        # Get events
        events, report_title, fight_info = get_events(
            api, report_code, fight_id, 
            CHARACTER_NAME if CHARACTER_NAME else None,
            source_id
        )
        
        # Generate filename if not specified
        if OUTPUT_FILE:
            filename = OUTPUT_FILE
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            char_part = f"_{CHARACTER_NAME}" if CHARACTER_NAME else f"_source{source_id}" if source_id else "_all"
            filename = f"warcraftlogs_{report_code}_fight{fight_info['id']}{char_part}_{timestamp}.csv"
        
        # Save to CSV
        save_to_csv(events, filename, report_title, fight_info)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())