#!/usr/bin/env python3
"""
Warcraft Logs CSV to Human-Readable Timeline Converter
Converts raw event data into a timeline of player actions
"""

import csv
import json
from datetime import timedelta
from pathlib import Path

# Common Priest spell ID mappings (expand as needed)
SPELL_NAMES = {
    # Damage spells
    585: "Smite",
    589: "Shadow Word: Pain",
    47666: "Penance (Damage)",
    
    # Healing spells
    47540: "Penance",
    47753: "Divine Star",
    47755: "Rapture",
    81751: "Atonement",
    94472: "Atonement (Crit)",
    33110: "Prayer of Mending",
    41635: "Prayer of Healing",
    143924: "Leech",
    208860: "Essence Font",
    270501: "Power Word: Fortitude",
    281469: "Mastery: Grace",
    
    # Buffs/Utility
    17: "Power Word: Shield",
    390677: "Light's Wrath",
    390692: "Spell Warding",
    390787: "Borrowed Time",
    388510: "From Darkness Comes Light",
    
    # Discipline specific
    1215503: "Atonement (Buff)",
    1217013: "Spirit Shell",
    1232567: "Shadow Covenant",
    1236937: "Evangelism",
    1240763: "Shadow Word: Death",
    
    # Generic/Unknown - will show ID if not in list
}

def ms_to_time(milliseconds):
    """Convert milliseconds to MM:SS.mmm format"""
    if not milliseconds:
        return "00:00.000"
    
    total_seconds = milliseconds / 1000
    minutes = int(total_seconds // 60)
    seconds = total_seconds % 60
    
    return f"{minutes:02d}:{seconds:06.3f}"

def get_spell_name(spell_id):
    """Get spell name from ID, or return ID if unknown"""
    if not spell_id:
        return "Unknown"
    
    spell_id = int(float(spell_id))
    return SPELL_NAMES.get(spell_id, f"Spell #{spell_id}")

def parse_csv_timeline(csv_file, player_source_id=None):
    """Parse CSV and create timeline of player actions"""
    
    events = []
    
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            # Skip empty rows
            if not row.get('timestamp'):
                continue
            
            # Filter for player's actions if source ID provided
            if player_source_id and row.get('sourceID') != str(player_source_id):
                continue
            
            event_type = row.get('type', '').lower()
            
            # Filter for direct player actions (casts, not passive procs)
            if event_type not in ['cast', 'begincast', 'removebuff', 'applybuff', 
                                 'applydebuff', 'removedebuff', 'damage', 'heal']:
                continue
            
            # Skip passive effects (Atonement healing ticks, etc.)
            spell_id = row.get('abilityGameID')
            if spell_id:
                spell_id = int(float(spell_id))
                
                # Skip Atonement healing ticks (81751, 94472)
                if spell_id in [81751, 94472] and event_type == 'heal':
                    continue
                
                # Skip Leech healing
                if spell_id == 143924:
                    continue
            
            events.append({
                'timestamp': int(row['timestamp']),
                'time_str': ms_to_time(int(row['timestamp'])),
                'type': event_type,
                'spell_id': spell_id,
                'spell_name': get_spell_name(spell_id),
                'source_id': row.get('sourceID'),
                'target_id': row.get('targetID'),
                'amount': row.get('amount'),
                'overheal': row.get('overheal'),
                'absorbed': row.get('absorbed'),
                'hitType': row.get('hitType')
            })
    
    # Sort by timestamp
    events.sort(key=lambda x: x['timestamp'])
    
    return events

def create_timeline_text(events, show_all=False):
    """Create human-readable timeline text"""
    
    timeline = []
    timeline.append("=" * 80)
    timeline.append("PLAYER ACTION TIMELINE")
    timeline.append("=" * 80)
    timeline.append("")
    
    # Group events by action type for summary
    casts = [e for e in events if e['type'] == 'cast']
    damages = [e for e in events if e['type'] == 'damage']
    heals = [e for e in events if e['type'] == 'heal']
    buffs = [e for e in events if e['type'] in ['applybuff', 'removebuff']]
    
    timeline.append(f"Total Events: {len(events)}")
    timeline.append(f"  • Casts: {len(casts)}")
    timeline.append(f"  • Damage Events: {len(damages)}")
    timeline.append(f"  • Healing Events: {len(heals)}")
    timeline.append(f"  • Buff Events: {len(buffs)}")
    timeline.append("")
    timeline.append("-" * 80)
    timeline.append("")
    
    # Create timeline
    for event in events:
        if not show_all and event['type'] not in ['cast', 'begincast']:
            continue
            
        time = event['time_str']
        spell = event['spell_name']
        event_type = event['type'].upper()
        
        # Format based on event type
        if event['type'] == 'cast':
            line = f"{time} | CAST | {spell}"
            
        elif event['type'] == 'damage':
            amount = event.get('amount', 0)
            if amount:
                line = f"{time} | DMG  | {spell} → {amount:,} damage"
            else:
                line = f"{time} | DMG  | {spell}"
                
        elif event['type'] == 'heal':
            amount = event.get('amount', 0)
            overheal = event.get('overheal', 0)
            if amount:
                if overheal and float(overheal) > 0:
                    line = f"{time} | HEAL | {spell} → {amount:,} ({overheal:,} overheal)"
                else:
                    line = f"{time} | HEAL | {spell} → {amount:,}"
            else:
                line = f"{time} | HEAL | {spell}"
                
        elif event['type'] in ['applybuff', 'applydebuff']:
            line = f"{time} | BUFF | Applied {spell}"
            
        elif event['type'] in ['removebuff', 'removedebuff']:
            line = f"{time} | BUFF | Removed {spell}"
            
        else:
            line = f"{time} | {event_type:4} | {spell}"
        
        # Add critical indicator
        if event.get('hitType') == '2':
            line += " [CRIT]"
            
        timeline.append(line)
    
    return "\n".join(timeline)

def create_rotation_summary(events):
    """Create a summary of the spell rotation"""
    
    casts = [e for e in events if e['type'] == 'cast']
    
    # Count spell usage
    spell_counts = {}
    for cast in casts:
        spell_name = cast['spell_name']
        spell_counts[spell_name] = spell_counts.get(spell_name, 0) + 1
    
    # Calculate CPM (Casts Per Minute)
    if casts:
        fight_duration = (casts[-1]['timestamp'] - casts[0]['timestamp']) / 1000 / 60  # in minutes
        if fight_duration > 0:
            cpm = len(casts) / fight_duration
        else:
            cpm = 0
    else:
        fight_duration = 0
        cpm = 0
    
    summary = []
    summary.append("\n" + "=" * 80)
    summary.append("ROTATION SUMMARY")
    summary.append("=" * 80)
    summary.append("")
    summary.append(f"Fight Duration: {fight_duration:.2f} minutes")
    summary.append(f"Total Casts: {len(casts)}")
    summary.append(f"Casts Per Minute (CPM): {cpm:.1f}")
    summary.append("")
    summary.append("Spell Usage:")
    summary.append("-" * 40)
    
    # Sort by count
    sorted_spells = sorted(spell_counts.items(), key=lambda x: x[1], reverse=True)
    for spell, count in sorted_spells:
        percentage = (count / len(casts)) * 100 if casts else 0
        summary.append(f"  {spell:<30} {count:3}x ({percentage:5.1f}%)")
    
    return "\n".join(summary)

def main():
    """Main execution"""
    print("\n" + "=" * 80)
    print("WARCRAFT LOGS CSV TO TIMELINE CONVERTER")
    print("=" * 80)
    
    # Get CSV file
    csv_file = input("\nEnter CSV filename: ").strip()
    
    if not Path(csv_file).exists():
        print(f"Error: File '{csv_file}' not found!")
        return
    
    # Get player source ID (optional)
    source_id_input = input("Enter player source ID (or press Enter to show all): ").strip()
    source_id = int(source_id_input) if source_id_input else None
    
    # Parse events
    print("\nParsing events...")
    events = parse_csv_timeline(csv_file, source_id)
    
    if not events:
        print("No events found!")
        return
    
    print(f"Found {len(events)} events")
    
    # Create outputs
    show_all = input("\nShow all events or just casts? (all/casts) [casts]: ").strip().lower()
    show_all_events = show_all == 'all'
    
    # Generate timeline
    timeline = create_timeline_text(events, show_all_events)
    rotation_summary = create_rotation_summary(events)
    
    # Save to file
    output_file = csv_file.replace('.csv', '_timeline.txt')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(timeline)
        f.write("\n")
        f.write(rotation_summary)
    
    print(f"\n✅ Timeline saved to: {output_file}")
    
    # Also print summary to console
    print(rotation_summary)
    
    # Ask if user wants to see the timeline
    show_timeline = input("\nShow timeline in console? (y/n): ").strip().lower()
    if show_timeline == 'y':
        print(timeline)

if __name__ == "__main__":
    main()