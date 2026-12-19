"""Pitch suggestions in semitones and milliseconds. No recipe ID depends on this list."""

# Short, positive attack gestures. A sound selection on the hardware never
# changes the player's knobs: these are authored into patches, not the DSP.
DROPS = {
    # The bass model already has Punch. Give the sub room and put the
    # sharper beater on the 909. Laser Kick already sweeps internally.
    'Analog Kick': (12, 18), 'Nine Punch': (24, 12), 'Dry Six': (9, 7),
    'Warehouse': (18, 15), 'Paper Kick': (5, 5), 'Subway': (2, 7),
    'Rubber Boot': (10, 31), 'Tight Room': (13, 9), 'Laser Kick': (5, 6),

    # Bend the shell, not the entire noise tail. For claps, sweep the
    # band-pass on the first burst before the later hands arrive.
    'Analog Snare': (4, 9), 'Nine Snare': (6, 8), 'Six Snare': (3, 5),
    'Wire Snare': (3, 7), 'Tin Snare': (5, 4), 'March': (2, 14), 'Brush': (1, 6),
    'Clap': (3, 5), 'Double Slap': (4, 6), 'Bleachers': (2, 7),
    'Palm': (1.5, 5), 'Tile Room': (2, 4), 'Snap Back': (6, 4),

    # Stretch low skins further than a tight stick or fingertip strike.
    'Floor Tom': (5, 39), 'Deep Tom': (7, 47), 'Rack Tom': (4, 25),
    'Skin Tom': (2, 23), 'Six Tom': (6, 15), 'Nine Tom': (8, 30),
    'Low Conga': (3, 28), 'High Conga': (2, 17), 'Bongo': (1.5, 8),
    'Tabla': (5, 43), 'Muted Palm': (1.5, 8), 'Wood Block': (2, 6),
    'Rim Shot': (5, 3), 'Clave': (1, 3), 'Cross Stick': (2, 4), 'Plywood': (3, 6),

    # Metal and grains: a tiny edge on the attack, no pitched whoosh.
    'Closed Hat': (2, 3), 'Nine Tick': (3, 3), 'Six Tick': (2, 2),
    'Pin Hat': (1.5, 2), 'Dust Hat': (1, 5), 'Glass Hat': (2, 4),
    'Open Hat': (1, 6), 'Nine Open': (2, 4), 'Six Open': (1, 5),
    'Steam': (1, 8), 'Loose Pedal': (1.5, 7), 'Crash': (1.5, 5),
    'Bronze Cymbal': (1, 6), 'China': (3, 7), 'Splash': (2, 4), 'Trash Lid': (4, 8),
    'Sand Ride': (1, 5), 'Steel Ride': (1.5, 4), 'Flat Ride': (1, 3), 'Dark Ride': (1, 7),
    'Egg': (1, 4), 'Rice': (1.5, 3), 'Seeds': (1, 5), 'Cabasa': (2, 5),

    # A mallet or string can start sharp; let the sustained note stay in tune.
    'Cowbell': (2, 5), 'Rail Bell': (3, 6), 'Agogo': (1, 4),
    'Small Block': (2, 4), 'Truck Bell': (4, 9), 'Temple Bell': (1, 10),
    'Door Chime': (.5, 5), 'Gamelan': (1, 8), 'Glass Bowl': (.5, 9), 'Iron Bell': (2, 6),
    'Thumb Piano': (1, 9), 'Wire Pluck': (1.5, 7), 'Rubber Band': (7, 36),
    'Bamboo': (1.5, 8), 'Muted String': (2, 10), 'Brass Stab': (1, 8),
    'Organ Cut': (.5, 5), 'Rave Stab': (2, 11), 'Funk Hit': (1, 6),
    'Alarm': (4, 25), 'Bass Chop': (3, 18),

    # Let effects and voiced syllables expose more of the curve.
    'Relay': (4, 3), 'Needle': (3, 2), 'Typewriter': (5, 4), 'Socket': (7, 3),
    'FM Zap': (12, 38), 'Ricochet': (7, 21), 'Arcade': (5, 16),
    'Meteor': (12, 89), 'Blip': (4, 9), 'Rust': (6, 63), 'Glitch': (9, 13),
    'Gravel': (4, 28), 'Ice Sheet': (2, 67), 'Yah': (3, 36),
    'Huh': (4, 24), 'Eep': (2, 16), 'Oh': (1.5, 56),

    # New skins need less pitch movement than the electronic kick.
    'Felt Kick': (7, 16), 'Suitcase': (4, 11), 'Big Skin': (9, 22),
    'Tea Towel': (2, 7), 'Piccolo': (3, 4), 'Field Drum': (2.5, 10),
    'Concert Tom': (5, 34), 'Rotary Tom': (6, 23), 'Heel Toe': (2, 8), 'Clay Pot': (3, 18),
    'Seed Pod': (1, 4), 'Sand Tube': (1, 3), 'Pebbles': (2, 8), 'Jingle Hat': (1, 5),
    'Anklets': (1, 6), 'Coin Hat': (2, 3), 'Zip Tie': (3, 26), 'Wash Board': (4, 41),
    'Bell & Bow': (1, 4), 'Dry Dome': (1.5, 4), 'Rivet Crash': (1, 9), 'Chain Splash': (2, 6),
    'Bowed Glass': (.5, 18), 'Wine Stem': (.5, 7), 'Cencerro': (2, 6), 'Spring Drop': (11, 57),
    'Finger Snap': (2, 5), 'Knuckle': (3, 7), 'Stick Tip': (1, 3), 'Hoop Knock': (3, 6),
    'Latch': (2, 3), 'Tss Kah': (3, 10), 'Chiff': (2, 12), 'Bubble': (7, 14),
    'Palm Bass': (2, 14), 'Gut String': (1.5, 9), 'Music Box': (.5, 5), 'Spring Wire': (4, 21),
    'Dub Chord': (.5, 8), 'Sun Porch': (.5, 6), 'Suspended': (1, 7), 'Cold Steps': (1.5, 10),
}

# Keep timekeepers and exposed melodies steady. The desk still offers
# an alternate gesture for each of these sounds.
STEADY = {
    'Brush', 'Steam', 'Dust Hat', 'Loose Pedal', 'Six Open', 'Open Hat',
    'Steel Ride', 'Sand Ride', 'Dark Ride', 'Flat Ride', 'Crash', 'Bronze Cymbal',
    'Egg', 'Seeds', 'Rice', 'Cabasa', 'Clave', 'Agogo', 'Temple Bell',
    'Glass Bowl', 'Door Chime', 'Gamelan', 'Thumb Piano', 'Organ Cut',
    'Brass Stab', 'Funk Hit', 'Ice Sheet', 'Needle',
    'Seed Pod', 'Sand Tube', 'Jingle Hat', 'Anklets', 'Bell & Bow', 'Dry Dome',
    'Rivet Crash', 'Bowed Glass', 'Wine Stem', 'Stick Tip', 'Palm Bass', 'Gut String',
    'Music Box', 'Dub Chord', 'Sun Porch', 'Suspended', 'Cold Steps',
}

# Different roles for the same instrument in specific grooves.
ACCENTS = {
    'Basement': {'Warehouse': (16, 16)},
    'Foundry': {'Warehouse': (28, 9), 'Trash Lid': (7, 11)},
    'Roller': {'Rack Tom': (6, 19)},
    'Sunday Dub': {'Deep Tom': (8, 59)},
    'Velvet Booth': {'Rubber Boot': (4, 19)},
    'Moon Pool': {'Rubber Boot': (6, 45)},
    'Junk Drawer': {'Rubber Band': (12, 48)},
    'Ghost Choir': {'Oh': (3, 75)},
    'Save Point': {'Arcade': (7, 22)},
}


def kit_drop(kit, sound):
    if kit == '808':
        return None
    return ACCENTS.get(kit, {}).get(sound, None if sound in STEADY else DROPS[sound])


def pitch_settings(kit, deck):
    values = {}
    for slot, sound in enumerate(deck, 1):
        drop = kit_drop(kit, sound)
        if drop:
            semitones, ms = drop
            values[f'{slot} Pitch Env'] = 1 + semitones / 12
            values[f'{slot} Pitch Decay'] = ms
    return values
