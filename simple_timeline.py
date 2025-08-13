#!/usr/bin/env python3
"""
Simple script to convert Warcraft Logs CSV to human timeline
Just edit the filename and run!
"""

import csv
from pathlib import Path

# EDIT THIS: Your CSV filename
CSV_FILE = "warcraftlogs_VQmcH2XMazJpLWY1_fight23_Saadxp_All_20250813_092636.csv"

# EDIT THIS: Your player's sourceID (10 for Saadxp)
PLAYER_SOURCE_ID = 10

# Common spell names (add more as needed)
SPELLS = {
    585: "Smite",
    589: "Shadow Word: Pain",
    47540: "Penance",
    47666: "Penance (Damage)",
    17: "Power Word: Shield",
    41635: "Prayer of Healing",
    33110: "Prayer of Mending",
    81751: "Atonement",
    94472: "Atonement (Crit)",
    1215503: "Atonement (Buff)",
    390787: "Borrowed Time",
}

def ms_to_time(ms):
    """Convert milliseconds to MM:SS.mmm"""
    if not ms: return "00:00.000"
    total_sec = int(ms) / 1000
    minutes = int(total_sec // 60)
    seconds = total_sec % 60
    return f"{minutes:02d}:{seconds:06.3f}"

# Read CSV
print(f"Reading {CSV_FILE}...")
timeline = []

with open(CSV_FILE, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    
    for row in reader:
        # Skip if not our player
        if row.get('sourceID') != str(PLAYER_SOURCE_ID):
            continue
            
        # Only get casts (player actions)
        if row.get('type') != 'cast':
            continue
            
        timestamp = row.get('timestamp')
        spell_id = row.get('abilityGameID')
        
        if timestamp and spell_id:
            time_str = ms_to_time(int(timestamp))
            spell_id_int = int(float(spell_id))
            spell_name = SPELLS.get(spell_id_int, f"Spell #{spell_id_int}")
            
            timeline.append(f"{time_str} - {spell_name}")

# Output
print(f"\nFound {len(timeline)} casts by player:\n")
print("=" * 50)
print("PLAYER CASTS TIMELINE")
print("=" * 50)

for line in timeline:
    print(line)

# Count spell usage
spell_counts = {}
for line in timeline:
    spell = line.split(" - ")[1]
    spell_counts[spell] = spell_counts.get(spell, 0) + 1

print("\n" + "=" * 50)
print("SPELL USAGE SUMMARY")
print("=" * 50)

sorted_spells = sorted(spell_counts.items(), key=lambda x: x[1], reverse=True)
for spell, count in sorted_spells:
    print(f"{spell:<25} {count:3}x")

# Save to file
output_file = CSV_FILE.replace('.csv', '_timeline.txt')
with open(output_file, 'w') as f:
    f.write("PLAYER CASTS TIMELINE\n")
    f.write("=" * 50 + "\n")
    for line in timeline:
        f.write(line + "\n")
    f.write("\n" + "=" * 50 + "\n")
    f.write("SPELL USAGE SUMMARY\n")
    f.write("=" * 50 + "\n")
    for spell, count in sorted_spells:
        f.write(f"{spell:<25} {count:3}x\n")

print(f"\n✅ Saved to: {output_file}")