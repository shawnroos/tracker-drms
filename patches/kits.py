"""Slot order follows the eight white keys, then pitched slot 9."""
from themes import THEMES
from character import settings as character_settings

KITS = {
    '808': ([], {}),
    '909': (['Nine Punch', 'Nine Snare', 'Nine Tick', 'Nine Open', 'Bleachers',
             'Rail Bell', 'Steel Ride', 'Cross Stick', 'Nine Tom'],
            {'Drive':.35, 'Squash':.22, '3 Pan':-.2, '7 Pan':.3, 'Squash 1':.3}),
    '606': (['Dry Six', 'Six Snare', 'Six Tick', 'Six Open', 'Palm',
             'High Conga', 'Splash', 'Clave', 'Six Tom'],
            {'Decay Scale':.4, 'Drive':.17, '3 Level':.8, '6 Pan':-.3}),
    'Metal': (['Warehouse', 'Tin Snare', 'Glass Hat', 'Loose Pedal', 'Trash Lid',
               'Truck Bell', 'Dark Ride', 'Iron Bell', 'Gamelan'],
              {'Drive':.74, 'Squash':.56, '7 Pan':-.35, '8 Pan':.35, 'Volume':.38}),
    'Texture': (['Laser Kick', 'Wire Snare', 'Egg', 'Steam', 'Glitch',
                 'Yah', 'Ice Sheet', 'Socket', 'Bamboo'],
                {'Decay Scale':.54, 'Squash':.45, '5 Pan':.45, '6 Pan':-.45,
                 '4 Filter':.65, 'Volume':.42}),
}

ORIGINAL = '13 9 3 6 253 4 13 8 173 9 36 14 253 8 93 94'
SHOWCASE = {
    '808': ('Originals','Round kick, mutual hat chokes and the pitched floor tom.',120,ORIGINAL),
    '909': ('Originals','A punchy kick under bright hats and a steel ride.',120,ORIGINAL),
    '606': ('Originals','Dry drums with a light conga and short clave.',120,ORIGINAL),
    'Metal': ('Originals','Driven scraps of metal around a low warehouse kick.',120,ORIGINAL),
    'Texture': ('Originals','Vocal hits and glitch accents above a laser kick.',120,ORIGINAL),
}

for name,(deck,mix,group,description,bpm,rhythm) in THEMES.items():
    if name in KITS:
        raise ValueError(name)
    KITS[name]=(deck,mix)
    SHOWCASE[name]=(group,description,bpm,rhythm)


KITS = {name: (deck, {**mix, **character_settings(name, deck)})
        for name,(deck,mix) in KITS.items()}


# Stored Preview values start at 2. Append only, regardless of folder sorting.
PREVIEWS = (
    '808', '909', '606', 'Metal', 'Texture', 'Basement', 'Acid Rain', 'Half Step',
    'Roller', 'Last Train', 'Pocket Tape', 'Velvet Booth', 'Sidewalk', 'Sunday Dub',
    'Night Bus', 'Courtyard', 'Bamboo Club', 'Palm Wine', 'Tin Roof', 'Procession',
    'Foundry', 'Switchyard', 'Junk Drawer', 'Clock Shop', 'Blacksmith', 'Pressure Hull',
    'Save Point', 'Dial Up', 'Moon Pool', 'Snow Globe', 'Ghost Choir', 'Solar Flare',
    'Dead Room', 'Loose Change', 'Palm Reader', 'Night Ferry', 'Glass House', 'Tin Spring',
    'Hand to Hand', 'Below Deck', 'Top Floor', 'Dry River',
    'Filament', 'Pocket Sand', 'Short Wave', 'Brake Dust',
)

# One note per occurrence of slot 9. Avoid the fixed drum keys (60–72).
DEFAULT_PHRASE = (48,53,55,59,55,53,48,50,52,55,57,59,57,55,52,50)
PHRASES = {
    'Hand to Hand': (53, 58, 53),
    'Below Deck': (48, 46, 43),
    'Top Floor': (53, 53, 58, 55),
    'Dry River': (52, 59, 55, 50),
    'Filament': (57, 52, 55, 50),
    'Pocket Sand': (55, 55, 58, 53, 55),
    'Short Wave': (52, 55, 50),
    'Brake Dust': (48, 51),
}


def melody(name):
    return iter(PHRASES.get(name, DEFAULT_PHRASE))


def steps(name):
    return [tuple(map(int,cell)) for cell in SHOWCASE[name][3].split()]
