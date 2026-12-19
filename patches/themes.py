"""Thematic bank. Each rhythm cell is a group of simultaneous slot numbers.
BPM and rhythm are audition directions, not sequencer data in the patch.
"""
THEMES = {}


def kit(name, description, bpm, rhythm, lineup, drive, squash, length, changes):
    mix={'Volume':.4,'Drive':drive,'Squash':squash,'Decay Scale':length,
         '3 Pan':-.18,'4 Pan':.18,'6 Pan':-.32,'7 Pan':.32,'8 Pan':.14}
    mix.update(changes)
    if name in THEMES:
        raise ValueError(name)
    THEMES[name]=(lineup.split('|'),mix,collection,description,bpm,rhythm)


collection='Dance floor'
kit('Basement','Four to the floor under a clipped organ chord.',124,
    '13 3 4 6 125 3 49 8 13 3 47 6 125 9 4 8',
    'Warehouse|Analog Snare|Nine Tick|Nine Open|Tile Room|Cabasa|Steel Ride|Cross Stick|Organ Cut',
    .39,.55,.46,{'Squash 1':.08,'9 Filter':.37,'4 Decay':.66,'5 Level':.68})

kit('Acid Rain','Short, bright ticks and a rubber bass line.',132,
    '13 9 4 39 12 8 49 6 13 9 47 9 125 3 4 69',
    'Dry Six|Six Snare|Pin Hat|Loose Pedal|Snap Back|Blip|Splash|Relay|Rubber Band',
    .52,.32,.37,{'9 Knob A':.82,'9 Knob B':.74,'9 Decay':.72,'Drive 3':.25})

kit('Half Step','A deep kick leaves space for the third-beat snare.',140,
    '13 3 7 3 39 8 13 6 25 3 4 9 13 36 8 3',
    'Subway|March|Dust Hat|Steam|Tile Room|Huh|China|Rim Shot|Bass Chop',
    .26,.67,.58,{'1 Decay':.68,'2 Tune':-.18,'Squash 1':0,'Squash 2':.25,'6 Filter':.32})

kit('Roller','Fast broken kicks, wire snares and a pitched tom turn.',170,
    '13 3 47 3 25 38 3 19 3 14 36 3 2 9 39 6',
    'Tight Room|Wire Snare|Nine Tick|Loose Pedal|Snap Back|Rice|Flat Ride|Muted Palm|Rack Tom',
    .31,.46,.36,{'2 Decay':.37,'8 Level':.5,'3 Level':.69,'9 Knob A':.73})

kit('Last Train','Offbeat chords and a metallic rail pulse.',115,
    '17 3 49 6 12 38 49 3 16 3 49 8 125 6 49 3',
    'Nine Punch|Brush|Six Tick|Nine Open|Double Slap|Rail Bell|Sand Ride|Typewriter|Brass Stab',
    .17,.41,.51,{'6 Level':.49,'9 Attack':.38,'9 Filter':.32,'5 Filter':.62})


collection='Back room'
kit('Pocket Tape','A papery kick and a lazy clap behind dusty hats.',84,
    '13 8 3 6 25 3 49 1 37 6 13 8 23 5 39 4',
    'Paper Kick|Brush|Dust Hat|Six Open|Palm|Egg|Dark Ride|Plywood|Muted String',
    .23,.38,.42,{'1 Knob B':.2,'2 Tune':-.24,'3 Filter':.28,'4 Filter':.29,'9 Level':.69})

kit('Velvet Booth','Soft brushes, warm low toms and a bright thumb piano.',76,
    '13 9 6 4 28 9 3 7 16 3 9 6 25 38 4 9',
    'Rubber Boot|Brush|Egg|Steam|Palm|Low Conga|Sand Ride|Cross Stick|Thumb Piano',
    .12,.17,.55,{'2 Attack':.33,'4 Level':.43,'6 Tune':-.18,'9 Decay':.67,'Drive 9':0})

kit('Sidewalk','Handclaps and shouted replies around a tight backbeat.',96,
    '13 6 3 18 25 3 4 6 19 3 17 8 25 6 39 4',
    'Tight Room|Analog Snare|Rice|Loose Pedal|Bleachers|Yah|Trash Lid|Double Slap|Funk Hit',
    .42,.32,.45,{'6 Level':.7,'8 Pan':.54,'6 Pan':-.56,'5 Knob A':.71,'9 Filter':.61})

kit('Sunday Dub','A one-drop rhythm with long toms and filtered organ.',72,
    '3 6 49 3 8 3 9 6 12 5 47 3 89 3 4 6',
    'Subway|Cross Stick|Seeds|Six Open|Tile Room|Agogo|Splash|Deep Tom|Organ Cut',
    .21,.24,.61,{'1 Tune':.11,'9 Filter':.25,'9 Decay':.28,'8 Decay':.78,'5 Level':.49})

kit('Night Bus','Skippy two-step hats over a low plucked refrain.',130,
    '13 3 49 8 25 36 4 9 3 17 39 6 25 3 4 18',
    'Analog Kick|Tin Snare|Pin Hat|Open Hat|Snap Back|Socket|Flat Ride|Clave|Wire Pluck',
    .19,.46,.39,{'3 Pan':-.44,'4 Pan':.44,'6 Level':.51,'9 Tune':-.33,'Squash 1':.1})


collection='Hands and wood'
kit('Courtyard','A conga conversation over a steady clave.',105,
    '13 6 8 39 2 4 36 8 15 3 69 7 2 38 4 9',
    'Deep Tom|High Conga|Egg|Cabasa|Palm|Low Conga|Small Block|Clave|Bongo',
    .11,.21,.46,{'3 Chokes':0,'4 Chokes':0,'2 Pan':.27,'6 Pan':-.27,'7 Level':.46})

kit('Bamboo Club','Hollow wooden knocks and interlocking pitched plucks.',112,
    '18 3 6 9 2 37 9 4 16 3 58 9 27 6 39 8',
    'Floor Tom|Wood Block|Seeds|Rice|Double Slap|Plywood|Small Block|Muted Palm|Bamboo',
    .08,.18,.43,{'2 Knob A':.23,'2 Decay':.13,'3 Chokes':0,'4 Chokes':0,'9 Knob B':.24})

kit('Palm Wine','A high bell keeps time against low, open skins.',118,
    '16 3 29 6 13 8 47 9 16 2 38 6 15 9 34 8',
    'Skin Tom|Low Conga|Rice|Egg|Palm|Agogo|High Conga|Cross Stick|Thumb Piano',
    .16,.2,.5,{'3 Chokes':0,'4 Chokes':0,'6 Decay':.22,'6 Level':.6,'8 Pan':.48})

kit('Tin Roof','Bright splashes and a tumbling six-beat hand-drum phrase.',94,
    '17 3 69 28 3 4 15 6 39 27 8 9',
    'Rack Tom|Bongo|Cabasa|Splash|Double Slap|Cowbell|China|Clave|Tabla',
    .22,.34,.47,{'7 Level':.41,'4 Level':.55,'4 Chokes':0,'3 Chokes':0,'9 Knob A':.67})

kit('Procession','A low marching pulse answered by a line of drums.',88,
    '12 3 6 28 15 9 27 6 12 3 89 2 17 4 69 5',
    'Deep Tom|March|Seeds|Crash|Bleachers|Floor Tom|Temple Bell|Rack Tom|Skin Tom',
    .28,.31,.53,{'2 Knob A':.31,'2 Level':.81,'6 Pan':-.65,'8 Pan':.66,'7 Attack':.22})


collection='Machine shop'
kit('Foundry','Heavy press strokes and a hot sheet of cymbal noise.',126,
    '13 6 4 8 12 3 7 69 13 8 4 6 125 9 3 8',
    'Warehouse|Tin Snare|Glass Hat|Trash Lid|Snap Back|Iron Bell|Crash|Relay|Rust',
    .91,.78,.4,{'Drive 1':.38,'Squash 1':.18,'4 Level':.62,'6 Tune':-.36,'9 Filter':.6})

kit('Switchyard','Crossing bells between uneven pairs of rail knocks.',116,
    '16 38 2 8 17 36 4 8 16 39 2 8 15 37 6 9',
    'Nine Punch|Cross Stick|Six Tick|Steam|Tile Room|Rail Bell|Steel Ride|Plywood|Truck Bell',
    .48,.52,.49,{'6 Pan':-.64,'9 Pan':.58,'8 Level':.74,'7 Filter':.61,'4 Attack':.47})

kit('Junk Drawer','Cutlery, switches and a spring that will not sit still.',108,
    '18 6 37 8 25 9 4 6 17 38 6 3 28 5 9 46',
    'Paper Kick|Wood Block|Needle|Cabasa|Palm|Typewriter|Small Block|Socket|Rubber Band',
    .33,.58,.34,{'2 Decay':.13,'6 Pan':-.7,'8 Pan':.7,'7 Decay':.16,'3 Chokes':0,'4 Chokes':0})

kit('Clock Shop','Alternating left and right ticks under a door chime.',100,
    '13 8 3 8 23 86 3 48 13 87 3 89 25 8 39 8',
    'Dry Six|Plywood|Relay|Blip|Snap Back|Glass Bowl|Agogo|Typewriter|Door Chime',
    .06,.28,.43,{'3 Pan':-.63,'8 Pan':.63,'6 Attack':.32,'9 Decay':.75,'5 Level':.49})

kit('Blacksmith','A hammer strikes two pitches of ringing steel.',92,
    '16 3 2 7 18 4 26 9 15 3 28 7 16 9 24 8',
    'Tight Room|March|Pin Hat|China|Palm|Truck Bell|Iron Bell|Tin Snare|Gamelan',
    .65,.39,.57,{'6 Pan':-.5,'7 Pan':.5,'8 Decay':.24,'Drive 9':.23,'9 Decay':.8})

kit('Pressure Hull','A deep boom, escaping air and distant sonar.',68,
    '19 3 6 4 28 3 7 9 13 6 4 8 25 3 9 7',
    'Subway|Wire Snare|Dust Hat|Steam|Tile Room|Gravel|Dark Ride|Low Conga|Blip',
    .37,.73,.63,{'1 Decay':.59,'2 Filter':.27,'4 Attack':.8,'6 Filter':.25,'9 Decay':.85,'Squash 1':0})


collection='Imaginary places'
kit('Save Point','Short arcade bleeps climbing out of a pixel kick.',150,
    '13 9 4 69 25 3 89 6 13 7 49 8 25 39 6 9',
    'Laser Kick|Six Snare|Needle|Ricochet|Snap Back|Eep|Door Chime|Blip|Arcade',
    .28,.3,.34,{'4 Level':.58,'6 Tune':.32,'7 Decay':.18,'9 Knob A':.64,'9 Knob B':.33})

kit('Dial Up','A scrambled call and response of modem chirps.',134,
    '18 36 4 9 23 6 89 7 13 59 6 4 28 3 9 67',
    'Dry Six|Tin Snare|Socket|Glitch|Double Slap|FM Zap|Alarm|Relay|Ricochet',
    .67,.51,.37,{'6 Pan':-.7,'7 Level':.46,'9 Pan':.53,'9 Tune':.24,'Drive 1':.11})

kit('Moon Pool','Distant drums under a slow, glassy melody.',74,
    '19 3 6 4 28 9 37 6 15 4 9 3 26 8 79 4',
    'Rubber Boot|Muted Palm|Egg|Ice Sheet|Tile Room|Glass Bowl|Oh|Wood Block|Temple Bell',
    .04,.29,.68,{'8 Decay':.18,'4 Attack':.8,'3 Chokes':0,'4 Chokes':0,'9 Attack':.51,'7 Level':.58})

kit('Snow Globe','Tiny shaker grains frame a music-box figure.',90,
    '19 3 69 7 23 9 4 8 15 39 7 6 24 9 38 6',
    'Paper Kick|Brush|Rice|Glass Hat|Palm|Needle|Door Chime|Small Block|Glass Bowl',
    .1,.1,.49,{'2 Attack':.27,'3 Pan':-.45,'6 Level':.42,'7 Decay':.44,'9 Knob B':.17})

kit('Ghost Choir','Four synthetic mouths trade phrases over a slow pulse.',82,
    '16 3 9 4 25 7 39 8 17 6 4 9 28 3 56 9',
    'Deep Tom|Brush|Seeds|Steam|Huh|Yah|Eep|Plywood|Oh',
    .15,.49,.58,{'6 Pan':-.59,'7 Pan':.63,'9 Attack':.36,'7 Level':.55,'5 Tune':-.19,'9 Decay':.7})

kit('Solar Flare','A sharp rave chord burns down into a falling zap.',144,
    '13 8 49 6 12 7 39 4 13 6 49 8 125 3 79 4',
    'Laser Kick|Nine Snare|Glass Hat|Crash|Bleachers|Meteor|Brass Stab|Glitch|Rave Stab',
    .81,.65,.42,{'Squash 1':.12,'Drive 1':.4,'6 Tune':.26,'7 Level':.62,'9 Knob B':.81})

collection='DRMS instruments'
kit('Dead Room','Felt beater, damp snare and a little space for a muted bass line.',94,
    '139 3 7 39 23 8 46 3 139 5 36 19 23 8 4 6',
    'Felt Kick|Tea Towel|Stick Tip|Jingle Hat|Finger Snap|Seed Pod|Bell & Bow|Hoop Knock|Palm Bass',
    .14,.29,.49,{'Touch':.58,'Saturate':.24,'1 Level':1,'7 Level':.55,'9 Level':.68,'2 Knob A':.68})

kit('Loose Change','Loose metal discs rattle between two dry mechanical taps.',112,
    '13 8 36 9 24 3 16 38 137 6 4 19 23 5 8 39',
    'Suitcase|Piccolo|Coin Hat|Anklets|Knuckle|Pebbles|Dry Dome|Latch|Rotary Tom',
    .28,.38,.45,{'Touch':.46,'Saturate':.18,'Knob Mode':1,'4 Level':.75,'6 Knob B':.67,'7 Level':.56})

kit('Palm Reader','A low pot and two open hand strokes under a scraped rhythm.',106,
    '136 8 49 5 23 69 18 4 137 6 59 3 24 8 36 9',
    'Big Skin|Field Drum|Sand Tube|Zip Tie|Heel Toe|Cencerro|Wash Board|Clay Pot|Gut String',
    .1,.21,.51,{'Touch':.7,'Grip':-.13,'3 Level':.54,'6 Level':.56,'7 Knob B':.83,'9 Level':.62})

kit('Night Ferry','Minor chords echo the offbeat, with a hiss and a spring on the turnaround.',78,
    '13 5 49 6 23 8 39 4 13 6 49 3 25 8 37 6',
    'Big Skin|Tea Towel|Stick Tip|Tss Kah|Chiff|Spring Drop|Rivet Crash|Bubble|Dub Chord',
    .31,.45,.54,{'Saturate':.37,'Touch':.39,'6 Level':.5,'7 Level':.42,'9 Knob A':.84,'9 Knob B':.38})

kit('Glass House','A high glass pair swells behind clipped major stabs and a music box.',122,
    '13 6 49 3 25 8 37 4 13 5 49 8 23 6 17 4',
    'Felt Kick|Piccolo|Seed Pod|Chain Splash|Sun Porch|Wine Stem|Bowed Glass|Finger Snap|Music Box',
    .08,.26,.44,{'Grip':-.2,'Touch':.46,'4 Level':.52,'6 Level':.51,'7 Level':.58,'9 Level':.65})

kit('Tin Spring','A concert tom and a stretched wire cut through bright suspended chords.',137,
    '139 8 3 16 25 3 48 7 13 6 39 4 23 59 8 37',
    'Suitcase|Field Drum|Coin Hat|Jingle Hat|Suspended|Concert Tom|Cold Steps|Hoop Knock|Spring Wire',
    .32,.41,.46,{'Saturate':.25,'Knob Mode':1,'Touch':.55,'6 Knob A':.71,'7 Level':.59,'9 Level':.62})

collection='Hybrids'
kit('Hand to Hand','One dry palm on the left, a whole crowd answering on the right.',102,
    '13 6 8 39 25 3 16 8 13 7 69 4 28 9 35 6',
    'Suitcase|Piccolo|Stick Tip|Six Open|Palm|Low Conga|Finger Snap|Bleachers|Heel Toe',
    .17,.27,.43,{'Touch':.51,'5 Pan':-.52,'8 Pan':.52,'5 Knob A':.18,'8 Knob A':.75,
                 '8 Level':.57,'2 Knob A':.66,'7 Level':.71,'9 Knob B':.72})

kit('Below Deck','A heavy sub pulse and a high-to-low chord roll in the gaps.',70,
    '13 6 49 8 3 7 16 3 125 8 49 6 13 5 37 9',
    'Subway|Wire Snare|Dust Hat|Chain Splash|Tile Room|Spring Drop|Oh|Bubble|Cold Steps',
    .23,.49,.56,{'Squash 1':0,'Saturate':.32,'1 Decay':.61,'4 Level':.42,'6 Level':.52,
                 '7 Filter':.33,'9 Knob A':.83,'9 Knob B':.56,'9 Level':.72,'Drive 9':.18})

kit('Top Floor','Low-to-high major stabs on the offbeat, with a skipping coin hat.',128,
    '13 3 49 6 125 38 49 3 17 6 49 8 123 5 49 6',
    'Nine Punch|Tea Towel|Coin Hat|Loose Pedal|Snap Back|Sand Tube|Bell & Bow|Cross Stick|Sun Porch',
    .26,.5,.45,{'Squash 1':.1,'Touch':.44,'3 Knob A':.71,'3 Level':.72,'5 Level':.55,
                '7 Level':.52,'9 Knob A':.79,'9 Knob B':.63,'9 Decay':.62,'9 Level':.79})

kit('Dry River','A hard block cuts across a loose gut string in groups of three.',98,
    '19 3 68 24 6 39 15 38 79 2 49 6',
    'Felt Kick|Field Drum|Seed Pod|Cabasa|Knuckle|Clay Pot|Agogo|Wood Block|Gut String',
    .08,.18,.5,{'3 Chokes':0,'4 Chokes':0,'Touch':.63,'2 Knob B':.23,'6 Knob A':.68,
                '7 Level':.44,'8 Decay':.18,'8 Level':.7,'9 Knob A':.24,'9 Knob B':.34})

kit('Filament','A thin wire melody between a bowed glass and a rough FM bell.',88,
    '19 3 6 48 23 9 17 6 39 5 8 4 27 6 39 8',
    'Big Skin|Brush|Glass Hat|Steam|Finger Snap|Bowed Glass|Temple Bell|Hoop Knock|Spring Wire',
    .12,.25,.51,{'Knob Mode':1,'3 Level':.49,'4 Level':.54,'6 Pan':-.56,'7 Pan':.55,
                 '6 Knob A':.72,'7 Knob B':.32,'7 Level':.46,'9 Knob A':.37,'9 Knob B':.29})

kit('Pocket Sand','Dense sand moves against sparse ankle bells over a muted bass figure.',91,
    '139 3 8 6 25 49 13 7 39 18 36 9 23 4 59 6',
    'Paper Kick|Tea Towel|Sand Tube|Anklets|Knuckle|Egg|Dry Dome|Plywood|Palm Bass',
    .24,.33,.48,{'Touch':.56,'Saturate':.29,'1 Knob B':.21,'2 Knob A':.8,'3 Level':.61,
                 '3 Knob B':.73,'4 Knob A':.34,'7 Level':.42,'9 Knob B':.66,'9 Decay':.72})

kit('Short Wave','Two clipped syllables trade places over a broken minor chord.',114,
    '13 5 39 6 28 4 17 3 16 39 5 8 23 7 49 6',
    'Laser Kick|Analog Snare|Stick Tip|Chiff|Huh|Yah|Glitch|Latch|Dub Chord',
    .32,.39,.43,{'Knob Mode':1,'5 Pan':-.42,'6 Pan':.46,'5 Knob A':.25,'6 Knob A':.7,
                 '5 Level':.7,'6 Level':.64,'7 Level':.5,'8 Knob A':.82,'9 Knob A':.73})

kit('Brake Dust','Fast machine breaks with a short snare and a spray of bright rivets.',162,
    '13 8 36 1 25 3 47 39 18 6 13 4 2 89 37 6',
    'Warehouse|Tin Snare|Jingle Hat|Nine Open|Double Slap|Zip Tie|Rivet Crash|Latch|Bass Chop',
    .64,.57,.35,{'Drive 1':.38,'Squash 1':.14,'2 Knob A':.8,'2 Decay':.41,'3 Level':.67,
                 '6 Knob A':.68,'6 Level':.52,'7 Level':.48,'8 Knob A':.71,'9 Filter':.35})
