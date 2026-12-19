# DRMS 0.10.0 · Tracker+ and Tracker Mini

**Desktop-tested candidate for Tracker Community Edition 1.1.1.** Not yet tested on hardware or approved by ear. No firmware changes or samples are required. Back up the card, power down the Tracker and start at low volume.

## Hear a kit before loading it

1. Stop the song. Choose DRMS, open **Load Patch**, then open **Previews**.
2. Highlight a kit and **hold Preview**. The kit plays one pass of its gallery groove at its own tempo. Release early to stop new hits. Existing hits decay naturally. Press again to restart.
3. For normal playing, load the same name from the parent DRMS folder. If you load a preview copy instead, set **Voice → Preview → Off** to get the usual kick back.

You can save a preview with a custom kit. Choose a groove by name under **Voice → Preview** and save the patch under a new name. The groove plays your current nine sounds. It does not record or replace Tracker patterns.

With Preview enabled, **any MIDI 60** triggers the groove, including a sequencer note. MIDI 61 still plays the kick. The regular kits, Init and older patches have Preview off.

## Build a kit

Open **Edit Patch → Voice**. The grid still calls this tile **Voice** so Tracker CE can add its Voice Sleep switch. The screen title is **Kit**.

1. Choose sounds in the first nine rows: **1 C5**, **2 D5**, **3 E5**, **4 F5**, **5 G5**, **6 A5**, **7 B5**, **8 C6** and **9 Pitched**. Changing a sound keeps that slot’s other settings.
2. Open the matching drum tile. The first three rows show what you can adjust. For example, **Felt Kick** gives you **Beater**, **Pillow** and **Shell** instead of **Punch**, **Click** and **Weight**.
3. Adjust **Drive Send** and **Squash Send** below Filter on that drum. Set the master **Drive** and **Squash** amounts below the sound choices on the Kit screen.

## Kit macros

Init, all 46 factory kits and their preview copies use the same six assignments.

| Macro | Destination | What moves |
|---|---|---|
| M1 | Decay Scale | Drum lengths |
| M2 | Squash | Compression |
| M3 | Drive | Distortion |
| M4 | Kit A | First character knob on all nine drums |
| M5 | Kit B | Second character knob on all nine drums |
| M6 | Kit C | Third character knob on all nine drums |

Try M6 on the 808. Turn right to add kick Weight, snare Rattle and clap Crowd together. Turn left to lighten the kick, quiet the wires and reduce the number of hands. Play the next hit to hear changes to the attack.

The last three rows on **Voice → Kit** set the starting positions of Kit A, B and C. Leave them at Neutral to sweep the full range with the macros. At +50 each drum moves halfway from its own setting to maximum. For example, 20% and 80% become 60% and 90%. At −50 those same drums move to 10% and 40%. The drum pages keep showing the local settings. Return to centre to hear those settings again, including any edits you made during the sweep.

Changing a sound changes what its three knobs do, not their order. M4–M6 work in both Classic and Morph. Randomize Patch keeps these assignments and the Kit settings. When you load an older saved patch, its own macro assignments take precedence.

## Third knob

At **50%** the third knob leaves the hit unchanged, even when you edit the first two knobs. The 808 and Init start there. The other 45 kits use selected third knobs. To hear a kit without those edits, return the third knob to 50% on each drum. Try these settings on a repeating note:

| Sound | Third knob | What changes |
|---|---|---|
| Analog Kick | Weight | Less or more low end between 6 and 100 ms. The first click stays put. |
| Analog Snare | Rattle | How long the wires buzz and how bright they sound. |
| Closed Hat | Metal | The spacing of the metallic overtones and the balance of attack and wash. |
| Clap | Crowd | One clap on the left, the original group at centre, seven bursts on the right. |
| Cowbell | Ring | The balance of the initial knock and the ringing tail. |
| Floor Tom | Hollow | A tuned resonance above the drum note. |
| Wood Block | Mallet | The sharpness and resonance of the strike. |
| Temple Bell | Feedback | How the oscillators feed back into the sound. |
| Yah | Accent | How the vowel starts. |
| Felt Kick | Shell | The resonances above the low note. |
| Tea Towel / Palm Bass | Tension | The spacing of the drum or string overtones. |
| Seed Pod | Fill | The number of collisions during the throw. |
| Bell & Bow | Alloy | The mix of overtones behind the ping. |
| Finger Snap | Surface | The noise and pitch of the second contact. |
| Dub Chord | Strum | High notes first on the left, together at centre, low notes first on the right. |

## Randomize Patch

Save any unsaved edits first. In **Edit Patch**, hold **Shift**. **Init Patch** changes to **Randomize Patch**. Press it to replace the current kit. Keep holding Shift and press again for another one. Without Shift you get the normal Init command.

The Tracker calls the result **Random**. Press **Save** to name and keep it. The file stores the actual settings, so loading it again does not roll another kit. This replaces the older randomizer that changed only Knobs A and B.

| Slots | Sound choices |
|---|---|
| 1 / 2 | Kick / snare, both centred |
| 3 / 4 | Closed / open hats with mutual choke |
| 5 | Clap or vocal |
| 6 | Hand drum, cowbell or shaker |
| 7 | Ride, cymbal or texture |
| 8 | Rim, click or zap |
| 9 | Tom, pluck, bell or stab at its home tuning |

Each roll varies all three knobs, tuning, levels, panning and decay within limits. The kick and snare get short pitch drops. All slots start with instant attack and filter bypass. Preview turns off so C5 plays the kick. Your pattern, macros, effect sends, expression controls and master settings stay as they were. If the previous mix is extreme, start from the regular 808.

## Pitch drop

Each slot has Pitch Env and Pitch Decay after Tune. Try the 909 kick at +24 st and 12 ms. Lower Pitch Env to Off to compare. For a longer bend, try the Deep Tom in Sunday Dub. The 808 and Init keep the extra envelope off.

## Expression

Open **Voice**. These settings apply to the kit. Save a new patch to keep them.

- **Touch** changes the sound of each hit with step volume or MIDI velocity. Start at 60%. Alternate soft and hard hits on D5. MIDI velocity 90 keeps the original tone. Off keeps the normal velocity response for level alone.
- **Grip** changes the length of snares, hats, shakers, claps, rides and cymbals. Turn left for tight hits or right for loose hits. It also changes clap spacing. Kicks and pitched slot 9 stay fixed. Adjust Grip on **Voice → Kit**.
- **Knob Mode → Morph** lets the knobs move several sound parameters at different rates. On Clap, raise Spread slowly from 50%. The bursts move apart first. Most of the extra brightness comes after 75%. Set all three knobs to 50% with Touch off and Grip neutral to hear the same centre as Classic.
- **Saturate** rounds off peaks across the full stereo mix after Squash, before Volume. Start near 30%. Drive still acts on each drum before its filter. Saturate also affects drums with their Drive and Squash sends at zero.
- **Strokes → On** gives five chromatic notes alternate attacks. Use chromatic note entry or MIDI. The Major pad layout omits them.

| MIDI | Key | Alternate stroke in the 808 |
|---:|---|---|
| 61 | C♯5 | Muted kick (normal kick while Preview is on) |
| 63 | D♯5 | Higher, sharper snare rimshot |
| 66 | F♯5 | Short pedal hat |
| 68 | G♯5 | Soft clap 28 ms before the main bursts |
| 70 | A♯5 | Damped cowbell |

Each stroke uses the same slot, sends and chokes as the white key below it. If slot 5 contains a sound other than a clap, G♯5 changes the second control and extends the decay instead.

Touch, Grip, Knob Mode and Strokes take effect on the next hit. The three knobs respond during playback. Turn them before the next hit to hear the full change. A finished attack cannot change, and the clap count and cowbell envelope are set at the strike. Saturate also responds during a hit.

Patches saved before 0.10 keep their drum settings, preview choice and macros. Kit A/B/C start at Neutral. **Voice Sleep resets to On** for these older patches. Turn it off again if needed. Patches from before 0.8 also start with each third knob at 50%. Save under a new name: older versions cannot read the Kit A/B/C assignments.

## Install

Check the SD card's root before copying. CE uses **System** first and falls back to **.system** only when System is absent. If neither contains your CE files, stop and set up CE first.

- **System card:** Merge the archive's System folder into the existing System folder. Do not replace the folder. Or, from the directory containing the zip, set CARD to the mounted card and run:

```sh
CARD=/Volumes/TRACKER
unzip -n DRMS-0.10.0.zip 'System/*' -d "$CARD"
```

- **Hidden .system only:** Extract the zip on your computer, not on the card. Copy `System/Synths/DRMS.psyn` to `.system/Synths/` and the contents of `System/Synths/Patches/DRMS/`, including its Previews subfolder, to `.system/Synths/Patches/DRMS/`. **Do not create System**: it would hide the files CE already uses.

Eject the card, insert it and start the Tracker. Select DRMS as a synth engine. Init Patch is the 808. There are 46 factory patches. Try 808, 909, 606, Metal and Texture first, or start with a theme:

| Collection | Kits |
|---|---|
| Dance floor | Basement, Acid Rain, Half Step, Roller, Last Train |
| Back room | Pocket Tape, Velvet Booth, Sidewalk, Sunday Dub, Night Bus |
| Hands and wood | Courtyard, Bamboo Club, Palm Wine, Tin Roof, Procession |
| Machine shop | Foundry, Switchyard, Junk Drawer, Clock Shop, Blacksmith, Pressure Hull |
| Imaginary places | Save Point, Dial Up, Moon Pool, Snow Globe, Ghost Choir, Solar Flare |
| DRMS instruments | Dead Room, Loose Change, Palm Reader, Night Ferry, Glass House, Tin Spring |
| Hybrids | Hand to Hand, Below Deck, Top Floor, Dry River, Filament, Pocket Sand, Short Wave, Brake Dust |

There are also 46 audition copies in the Previews folder. If another plugin already uses type 701, remove that conflict before installing.

## Try the Hybrids

Hold Preview on each kit in the Previews folder. Load its regular copy to play it yourself.

| Kit | BPM | Listen for |
|---|---:|---|
| Hand to Hand | 102 | A single Palm clap at 10% Crowd on the left. Bleachers answers at 98% on the right. |
| Below Deck | 70 | Subway at 91% Weight under a descending Cold Steps strum. |
| Top Floor | 128 | A bright coin hat between offbeat Sun Porch chords. Strum at 94% starts on the low note. |
| Dry River | 98 | A hard Wood Block, short Agogo ring and slack Gut String in a 12-step phrase. |
| Filament | 88 | Spring Wire at 93% Tension, with a bowed glass on one side and a rough bell on the other. |
| Pocket Sand | 91 | A dense Sand Tube beside sparse Anklets and a muted bass. |
| Short Wave | 114 | Contrast Huh at 12% Accent with Yah at 91%. |
| Brake Dust | 162 | A tight wire rattle leaves room for bright rivets between snare hits. |

The previous 37 non-808 kits keep their sounds and rhythms. Try Roller for a shorter wire buzz or Night Ferry for a rolled chord. The 808 has not changed.

## Try the new instruments

The 42 new sounds follow Bass Chop in every Sound menu. The six DRMS instruments kits use them exclusively. Touch is already active in these kits.

- **Dead Room:** On the snare, raise Cloth to damp the shell, then turn Wires up. Play the bass below C5.
- **Loose Change:** Hold a steady pattern and turn Travel on slot 8 to separate the two clicks.
- **Palm Reader:** Accent Heel Toe and turn Edge up for a slap. Try both directions of Pull on Zip Tie.
- **Night Ferry:** Play a bass-register note. Turn Voicing up to add a seventh and then a ninth. The entire chord counts as one hit.
- **Glass House:** Increase Rub on Bowed Glass for a softer onset. Turn Beating up to separate the pitches.
- **Tin Spring:** Compare the short suspended chord and the pitched Spring Wire. Use Grip to tighten the hats without shortening the string.

## Play

| MIDI | Slot | Init sound |
|---|---:|---|
| 60–61 | 1 | Kick |
| 62–63 | 2 | Snare |
| 64 | 3 | Closed hat |
| 65–66 | 4 | Open hat |
| 67–68 | 5 | Clap |
| 69–70 | 6 | Cowbell |
| 71 | 7 | Cymbal |
| 72 | 8 | Rim shot |
| 0–59 and 73–127 | 9 | Pitched tom |

Use MIDI numbers: the Tracker may label middle C as C5 instead of C4. Slot 9 transposes relative to MIDI 60. With Strokes off, each pair in the table plays the same sound. Notes are one-shots. Note-off does not stop a sound.

The kit uses one firmware voice and plays four hits at once. A fifth hit replaces the quietest, protecting recent attacks when possible. Repeating a slot or the same pitched note retriggers it. Set Chokes on the slot that should stop another. The two hats stop each other. When both arrive together, the last wins.

The first nine tiles use the firmware's built-in icons. In order: **Kick, Snare, Hihat, Hihat, Perc, Perc, Cymbal, Perc, Tom**. The first Hihat is slot 3 (closed); the second is 4 (open). Perc covers slots 5, 6 and 8. These are fixed positions, not labels that follow sound changes. Open a tile and check the number in the heading to identify the slot. Tune is in semitones, Attack in milliseconds and Decay in percent. Decay 50% is the recipe's normal length. Filter is low-pass left, off at centre, high-pass right. Velocity sets hit gain directly.

The Kit screen also holds Decay Scale, Saturate, Volume, the expression controls, Preview and the firmware's Voice Sleep switch. The compressor hears dry slots too. To duck the hats without compressing the kick, turn up Squash and set **Kick → Squash Send** to zero. See [Kit macros](#kit-macros) for the default assignments. There is no Velocity tile. Custom icons appear in the listening desk, not on the device.

## Update or remove

Back up your patches. An update replaces the 46 factory files and their 46 preview copies, so rename personal versions first. On a **System** card only, with CARD set as above:

```sh
unzip -o DRMS-0.10.0.zip 'System/*' -d "$CARD"
```

On a hidden card repeat the manual copy, replacing only the matching files. To uninstall, back up projects and patches that rely on DRMS, then remove only DRMS.psyn and the 92 supplied .patch files from the active synth directory. Leave your own patches and other engines alone.
