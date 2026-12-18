# DRMS 0.3.0 · Tracker+ and Tracker Mini

**Desktop-tested candidate for Tracker Community Edition 1.1.1.** Not yet tested on hardware or approved by ear. No firmware changes or samples are required. Back up the card, power down the Tracker and start at low volume.

## Hear a kit before loading it

1. Stop the song. Choose DRMS, open **Load Patch**, then open **Previews**.
2. Highlight a kit and **hold Preview**. The kit plays one pass of its gallery groove at its own tempo. Release early to stop new hits. Existing hits decay naturally. Press again to restart.
3. For normal playing, load the same name from the parent DRMS folder. If you load a preview copy instead, set **Voice → Preview → Off** to get the usual kick back.

You can save a preview with a custom kit. Choose a groove by name under **Voice → Preview** and save the patch under a new name. The groove plays your current nine sounds. It does not record or replace Tracker patterns.

With Preview enabled, **any MIDI 60** triggers the groove, including a sequencer note. MIDI 61 still plays the kick. The regular kits, Init and older patches have Preview off.

## Pitch drop

Each slot has Pitch Env and Pitch Decay after Tune. Try the 909 kick at +24 st and 12 ms. Lower Pitch Env to Off to compare. For a longer bend, try the Deep Tom in Sunday Dub. The 808 and Init keep the extra envelope off.

Version 0.1 patches retain their original controls; the new envelope starts off. The firmware resets its Voice Sleep switch to On when opening an older patch. Version 0.2 patches keep their pitch settings. Back up older files before saving in 0.3.

## Install

Check the SD card's root before copying. CE uses **System** first and falls back to **.system** only when System is absent. If neither contains your CE files, stop and set up CE first.

- **System card:** Merge the archive's System folder into the existing System folder. Do not replace the folder. Or, from the directory containing the zip, set CARD to the mounted card and run:

```sh
CARD=/Volumes/TRACKER
unzip -n DRMS-0.3.0.zip 'System/*' -d "$CARD"
```

- **Hidden .system only:** Extract the zip on your computer, not on the card. Copy `System/Synths/DRMS.psyn` to `.system/Synths/` and the contents of `System/Synths/Patches/DRMS/`, including its Previews subfolder, to `.system/Synths/Patches/DRMS/`. **Do not create System**: it would hide the files CE already uses.

Eject the card, insert it and start the Tracker. Select DRMS as a synth engine. Init Patch is the 808. There are 32 factory patches. Try 808, 909, 606, Metal and Texture first, or start with a theme:

| Collection | Kits |
|---|---|
| Dance floor | Basement, Acid Rain, Half Step, Roller, Last Train |
| Back room | Pocket Tape, Velvet Booth, Sidewalk, Sunday Dub, Night Bus |
| Hands and wood | Courtyard, Bamboo Club, Palm Wine, Tin Roof, Procession |
| Machine shop | Foundry, Switchyard, Junk Drawer, Clock Shop, Blacksmith, Pressure Hull |
| Imaginary places | Save Point, Dial Up, Moon Pool, Snow Globe, Ghost Choir, Solar Flare |

There are also 32 audition copies in the Previews folder. If another plugin already uses type 701, remove that conflict before installing.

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

Use MIDI numbers: the Tracker may label middle C as C5 instead of C4. Slot 9 transposes relative to MIDI 60. The other slots ignore pitch differences between keys in the same row. Notes are one-shots. Note-off does not stop a sound.

The kit uses one firmware voice and plays four hits at once. A fifth hit replaces the quietest, protecting recent attacks when possible. Repeating a slot or the same pitched note retriggers it. Set Chokes on the slot that should stop another. The two hats stop each other. When both arrive together, the last wins.

The first nine tiles use the firmware's built-in icons. In order: **Kick, Snare, Hihat, Hihat, Perc, Perc, Cymbal, Perc, Tom**. The first Hihat is slot 3 (closed); the second is 4 (open). Perc covers slots 5, 6 and 8. These are fixed positions, not labels that follow sound changes. Open a tile and check the number before Sound to identify the slot. The Knob A and B values show their current functions. After changing Sound, turn a knob or reopen the tile if the value text is stale. Tune is in semitones, Attack in milliseconds and Decay in percent. Decay 50% is the recipe's normal length. Filter is low-pass left, off at centre, high-pass right. Velocity sets hit gain directly.

Voice holds Decay Scale, Squash, Drive, Volume, the nine sends for each effect, Preview and the firmware's Voice Sleep switch. The compressor hears dry slots too. To duck the hats without compressing the kick, turn up Squash and set Squash 1 to zero. M1–M6 control Decay Scale, Squash, Drive, Slot 1 A, Slot 2 A and Slot 3 Filter. There is no Velocity tile. Custom icons appear in the listening desk, not on the device.

## Update or remove

Back up your patches. An update replaces the 32 factory files and their 32 preview copies, so rename personal versions first. On a **System** card only, with CARD set as above:

```sh
unzip -o DRMS-0.3.0.zip 'System/*' -d "$CARD"
```

On a hidden card repeat the manual copy, replacing only the matching files. To uninstall, back up projects and patches that rely on DRMS, then remove only DRMS.psyn and the 64 supplied .patch files from the active synth directory. Leave your own patches and other engines alone.
