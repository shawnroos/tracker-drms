"""Third knob settings in displayed percent. Unlisted drums keep their designed centre."""

# Address each drum by sound rather than pad number: a lineup edit must not
# silently turn a handclap setting into a bass adjustment.
CHARACTER = {
    # Familiar machines: let the 909 carry more low end and keep the 606 short.
    '909': {'Nine Punch':68, 'Nine Snare':62, 'Nine Tick':39, 'Steel Ride':67},
    '606': {'Dry Six':32, 'Six Snare':27, 'Six Tick':61, 'Palm':19},
    'Metal': {'Warehouse':69, 'Glass Hat':32, 'Truck Bell':82, 'Iron Bell':73, 'Gamelan':36},
    'Texture': {'Egg':27, 'Glitch':81, 'Yah':74, 'Ice Sheet':33, 'Bamboo':62},

    # Give open hats room; keep rapid backbeats out of the following step.
    'Basement': {'Warehouse':73, 'Analog Snare':33, 'Nine Open':69, 'Tile Room':67, 'Organ Cut':38},
    'Acid Rain': {'Dry Six':61, 'Pin Hat':32, 'Snap Back':16, 'Rubber Band':78},
    'Half Step': {'Subway':78, 'March':71, 'Dust Hat':31, 'Tile Room':82, 'Huh':34},
    'Roller': {'Tight Room':64, 'Wire Snare':21, 'Loose Pedal':67, 'Snap Back':22, 'Rack Tom':81},
    'Last Train': {'Brush':33, 'Rail Bell':79, 'Double Slap':19, 'Brass Stab':63},

    # Back room: fewer hands and softer ticks, except for Sidewalk's crowd.
    'Pocket Tape': {'Paper Kick':68, 'Brush':30, 'Dust Hat':26, 'Palm':20, 'Muted String':37},
    'Velvet Booth': {'Rubber Boot':62, 'Brush':67, 'Egg':32, 'Low Conga':75, 'Thumb Piano':36},
    'Sidewalk': {'Analog Snare':29, 'Bleachers':92, 'Yah':76, 'Double Slap':8},
    'Sunday Dub': {'Subway':71, 'Tile Room':74, 'Agogo':21, 'Deep Tom':88, 'Organ Cut':34},
    'Night Bus': {'Analog Kick':63, 'Tin Snare':24, 'Pin Hat':27, 'Open Hat':78, 'Wire Pluck':72},

    # Contrast hollow and solid skins, or hammer and resonator.
    'Courtyard': {'High Conga':82, 'Low Conga':16, 'Palm':17, 'Small Block':34, 'Bongo':72},
    'Bamboo Club': {'Wood Block':19, 'Seeds':32, 'Small Block':78, 'Muted Palm':75, 'Bamboo':30},
    'Palm Wine': {'Skin Tom':79, 'Low Conga':32, 'Agogo':71, 'High Conga':81, 'Thumb Piano':61},
    'Tin Roof': {'Rack Tom':26, 'Splash':69, 'Double Slap':31, 'Cowbell':28, 'Tabla':83},
    'Procession': {'Deep Tom':77, 'March':69, 'Bleachers':84, 'Floor Tom':20, 'Rack Tom':80},

    'Foundry': {'Warehouse':79, 'Tin Snare':28, 'Trash Lid':82, 'Iron Bell':76, 'Rust':64},
    'Switchyard': {'Six Tick':26, 'Steam':68, 'Rail Bell':21, 'Truck Bell':87},
    'Junk Drawer': {'Wood Block':85, 'Needle':31, 'Palm':12, 'Small Block':18, 'Socket':76},
    'Clock Shop': {'Dry Six':30, 'Relay':26, 'Agogo':17, 'Typewriter':68, 'Door Chime':37},
    'Blacksmith': {'March':25, 'Truck Bell':83, 'Iron Bell':69, 'Tin Snare':66, 'Gamelan':27},
    'Pressure Hull': {'Subway':85, 'Wire Snare':72, 'Steam':26, 'Low Conga':10, 'Blip':63},

    'Save Point': {'Laser Kick':64, 'Six Snare':24, 'Eep':78, 'Door Chime':32, 'Arcade':76},
    'Dial Up': {'Socket':23, 'Glitch':87, 'FM Zap':72, 'Alarm':29, 'Ricochet':66},
    'Moon Pool': {'Rubber Boot':68, 'Glass Bowl':34, 'Oh':22, 'Wood Block':16, 'Temple Bell':63},
    'Snow Globe': {'Rice':24, 'Glass Hat':71, 'Palm':17, 'Door Chime':64, 'Glass Bowl':28},
    'Ghost Choir': {'Huh':28, 'Yah':74, 'Eep':64, 'Oh':15},
    'Solar Flare': {'Laser Kick':64, 'Crash':76, 'Bleachers':79, 'Meteor':32, 'Rave Stab':73},

    'Dead Room': {'Felt Kick':72, 'Tea Towel':28, 'Finger Snap':22, 'Seed Pod':27, 'Palm Bass':19},
    'Loose Change': {'Coin Hat':72, 'Anklets':29, 'Pebbles':76, 'Dry Dome':69, 'Latch':21},
    'Palm Reader': {'Big Skin':65, 'Sand Tube':32, 'Zip Tie':71, 'Heel Toe':22, 'Clay Pot':82},
    'Night Ferry': {'Big Skin':72, 'Tea Towel':34, 'Spring Drop':70, 'Bubble':25, 'Dub Chord':89},
    'Glass House': {'Seed Pod':27, 'Sun Porch':18, 'Wine Stem':73, 'Bowed Glass':26, 'Music Box':66},
    'Tin Spring': {'Field Drum':73, 'Suspended':81, 'Concert Tom':31, 'Cold Steps':39, 'Spring Wire':85},

    # Hybrids: the preview phrases are written around these gestures.
    'Hand to Hand': {'Suitcase':60, 'Piccolo':77, 'Palm':10, 'Bleachers':98, 'Finger Snap':81, 'Low Conga':23},
    'Below Deck': {'Subway':91, 'Wire Snare':22, 'Dust Hat':26, 'Tile Room':77, 'Spring Drop':24, 'Cold Steps':30},
    'Top Floor': {'Nine Punch':69, 'Tea Towel':27, 'Coin Hat':77, 'Loose Pedal':28, 'Bell & Bow':68, 'Sun Porch':94},
    'Dry River': {'Felt Kick':32, 'Field Drum':26, 'Seed Pod':20, 'Wood Block':90, 'Clay Pot':84, 'Agogo':24, 'Gut String':12},
    'Filament': {'Big Skin':76, 'Brush':34, 'Glass Hat':61, 'Bowed Glass':18, 'Temple Bell':82, 'Spring Wire':93},
    'Pocket Sand': {'Paper Kick':73, 'Tea Towel':31, 'Sand Tube':78, 'Anklets':32, 'Knuckle':24, 'Palm Bass':20},
    'Short Wave': {'Laser Kick':33, 'Huh':12, 'Yah':91, 'Chiff':29, 'Glitch':84, 'Dub Chord':72},
    'Brake Dust': {'Warehouse':67, 'Tin Snare':24, 'Jingle Hat':81, 'Rivet Crash':87, 'Latch':16, 'Bass Chop':73},
}


def settings(name, deck):
    if name == '808':
        return {}
    values = {}
    for sound, percent in CHARACTER[name].items():
        if sound not in deck or not 0 <= percent <= 100:
            raise ValueError((name,sound,percent))
        # ID 136 used to be Voice Sleep. Stored 1 is the neutral 50%.
        values[f'{deck.index(sound)+1} Knob C'] = .5 + percent/100
    return values
