"""Slot order follows the eight white keys, then pitched slot 9."""
from themes import THEMES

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


# Stored Preview values start at 2. Append only, regardless of folder sorting.
PREVIEWS = (
    '808', '909', '606', 'Metal', 'Texture', 'Basement', 'Acid Rain', 'Half Step',
    'Roller', 'Last Train', 'Pocket Tape', 'Velvet Booth', 'Sidewalk', 'Sunday Dub',
    'Night Bus', 'Courtyard', 'Bamboo Club', 'Palm Wine', 'Tin Roof', 'Procession',
    'Foundry', 'Switchyard', 'Junk Drawer', 'Clock Shop', 'Blacksmith', 'Pressure Hull',
    'Save Point', 'Dial Up', 'Moon Pool', 'Snow Globe', 'Ghost Choir', 'Solar Flare',
    'Dead Room', 'Loose Change', 'Palm Reader', 'Night Ferry', 'Glass House', 'Tin Spring',
)


def steps(name):
    return [tuple(map(int,cell)) for cell in SHOWCASE[name][3].split()]
