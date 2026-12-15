# Pilot review

In pilot review you prepare an excerpt of a recording, listen to each piece of adult speech in it, choose its labels, approve it, and finally export the approved clips. Nothing is approved until you approve it.

The pictures on this page show generated tones and made-up metadata. Their labels only show the controls.

## Prepare a recording

![Prepare > One recording with a WAV file, its ITS file, an output folder and the preparation settings](../images/prepare.jpg)

On the **Prepare** tab, the **One recording** page prepares an excerpt of one recording. Start with a short excerpt so you can check its timing and labels before you prepare more.

1. Next to **WAV recording**, choose an uncompressed WAV file with **Browse**, or type its path. If an ITS file with the same name is in the same folder, ADELA fills in **Paired ITS** for you. You can also choose the ITS file yourself.
2. Check **Output folder**. Runs are saved there; choose a folder that is approved for study data and backed up.
3. Check **Group**. **Auto** looks for a folder named `NH` or `HA` in the recording's path and shows what it found. Otherwise it uses **Reference**.
4. Enter **Start seconds** and **Excerpt seconds**. The default excerpt is 300 seconds; the longest is 3,600.
5. Leave **Refine adult boundaries using Praat pauses** on to split adult segments at pauses and trim quiet edges, or clear it to keep the ITS boundaries.
6. Leave **Suggest CDS/ADS** on for draft speaker and listener labels.
7. Choose **Prepare draft**. When the draft is ready, **Review > Guided review** opens.

Matching WAV and ITS names do not prove that the files belong together. Listen to a few candidates and check their timing. Without an ITS file, every sounding region becomes a candidate and the speaker stays unknown; noise, television and the child's voice can then appear among the candidates.

## Prepare a whole folder

![Prepare > Whole folder with finished excerpts of generated recordings](../images/batch.jpg)

1. On **Prepare > Whole folder**, choose the **Recording folder** and the **Output folder**.
2. Choose **Scan folder**. Check the WAV files, the groups ADELA found, missing ITS pairs and any file errors. Nothing is prepared yet.
3. Set **Excerpts** to **first** for the first excerpt of each recording, or **all** for consecutive excerpts that cover every recording.
4. Set **Seconds per excerpt** and, if needed, a **Group override**. The refinement and CDS/ADS settings come from **Prepare > One recording**.
5. Choose **Prepare batch**. A recording that fails is reported, and the others continue.
6. Select a finished row and choose **Open selected run** to review it on the **Review** tab.

Progress is saved after every excerpt in `batch.json` and `batch_report.csv`. **Stop after current excerpt** lets the current excerpt finish. **Resume batch** continues later: choose the folder that contains `batch.json`, and finished excerpts are skipped.

If a source file changes, start a new batch. When a finished run is missing, its status becomes `needs_check`, so an existing review is never replaced without notice. The scan skips generated outputs, Python environments and symbolic links.

## Listen, label and approve

![Review > Guided review with a waveform, the suggestion sentence, label buttons and the approval controls](../images/guided.jpg)

The **Review** tab has three pages. **Guided review** shows one candidate at a time. The numbers in the picture match the steps below.

1. Choose **Play interval** to hear the candidate, or **Play context** (<kbd>F5</kbd>) to hear one second before and after as well. **Loop interval** repeats it; **Speed** slows it to 0.85 or 0.75 without changing the pitch. <kbd>Esc</kbd> stops.
2. Read the sentence under the waveform. It says what ADELA suggests and which turns the suggestion rests on.
3. Choose a **Speaker and listener**, a **Valence** and an **Arousal**. The chosen button in each group is tinted, bold and ticked. You can also use the arrow keys and <kbd>Space</kbd>.
4. If the boundaries are wrong, type new **Start seconds** and **End seconds** and choose **Apply boundaries**, or edit the candidate in Praat.
5. Enter your **Reviewer ID** at the bottom, then choose **Approve and next** (<kbd>Ctrl</kbd>+<kbd>Enter</kbd>).

If something is missing, ADELA names it beside the button and outlines it in red. Unknown labels cannot be approved.

Other controls:

| Control | What it does |
| --- | --- |
| **Save labels** (<kbd>Ctrl</kbd>+<kbd>S</kbd>) | Saves the labels without approving |
| **Previous**, **Next** (<kbd>Ctrl</kbd>+<kbd>Left</kbd>, <kbd>Ctrl</kbd>+<kbd>Right</kbd>) | Move between candidates; valid edits are saved first |
| **Exclude interval** | Takes the candidate out of the review after you confirm; its labels are cleared |
| **Undo last change** | Restores the annotations and approvals from before your last saved change in this session |
| **Restore saved form** | Brings back the form saved automatically, for example after ADELA closed |
| **Reset form** | Discards the unsaved form and shows the saved labels |
| **Review list** | Shows every interval in a table |
| **Play after Next** | Plays each candidate as soon as you move to it |

Your reviewer ID is cleared when you open another run or restart ADELA, so nobody else approves under your ID by mistake.

When every candidate is approved or excluded, ADELA says so.

## The review table

![Review > Table and Praat with intervals labeled in words, a waveform with a seconds axis and the approval controls](../images/review.jpg)

**Review > Table and Praat** lists every interval of the run, so you can check several at once. Use **Show** to list only the intervals that need review, are approved or are excluded, or to put flagged intervals first.

The waveform shows the interval with one second of context on each side, a seconds axis, and a red playhead while the audio plays. Below it, a sentence explains the suggestion.

The **Interval** column numbers the candidates 1, 2, 3 in time order. An excluded interval keeps its number.

Every screen shows labels in words; the TextGrid and the exports keep the codes:

| Label | Codes | Meaning |
| --- | --- | --- |
| Speaker and listener | `FAN-CDS`, `FAN-ADS`, `MAN-CDS`, `MAN-ADS` | Adult speaker class, and whether the speech is addressed to the child or to an adult |
| Valence | `+1`, `0`, `-1` | Positive, neutral or negative |
| Arousal | `+1`, `-1` | High or low |
| Unknown | `?`, `FAN-?`, `MAN-?` | Still needs a decision |

Apply your study's coding protocol when you choose labels. FAN and MAN are speaker classes from the LENA metadata, not known people.

**Apply boundaries to all tiers** moves the interval to the typed times on all three tiers. Boundaries shared with a neighbor move together. If a change is refused, the message says why: a start after the end, a time outside the excerpt, or a move that would remove a neighboring interval.

An approval belongs to the exact boundaries and labels you reviewed. Changing them removes the approval.

## Edit in Praat

![The Praat TextGrid editor with the speaker, valence and arousal tiers](../images/praat.jpg)

Praat is optional. Install it from the [Praat website](https://www.fon.hum.uva.nl/praat/download_win.html), then choose `Praat.exe` with **Browse** beside **Praat executable** on **Prepare > One recording**.

1. Save your work in any other Praat window and close it.
2. Select a candidate and choose **Open in Praat** (<kbd>F6</kbd>).
3. Correct the boundaries and labels in Praat. While Praat is open, ADELA pauses its own editing, approval and export. **Previous** and **Next** still move the Praat editor.
4. Return to ADELA and choose **Finish and save Praat**. ADELA saves the TextGrid, closes the Praat session and reloads the annotations.

When you finish, Praat may show a **Trust** window. Choose **Yes, I allow this script to perform the action that it requests**. Do not choose **Cancel**. If Praat says the phonetic font is not available, choose **OK**; the annotations are not affected.

ADELA keeps a copy of the TextGrid in the run's `history` folder before Praat opens. If Praat is closed with its own window controls, ADELA warns you and reloads the TextGrid if it changed. In Praat, <kbd>Shift</kbd> and drag moves boundaries that share a time on several tiers.

If the tiers stop sharing the same boundaries, **Align to speaker tier** on **Review > Table and Praat** rebuilds the valence and arousal intervals from the speaker tier. Labels that conflict become unknown, and a backup is kept.

## Export approved clips

Choose **Export approved** when you have reviewed the intervals you want to use. ADELA writes a new folder with only the approved clips, their labels and approval records, their measurements, and `coverage.csv`, which counts approved clips in each of the 24 combinations of speaker, listener, valence and arousal.

An export never includes the full excerpt, the draft labels or the original file paths. If anything changes while the export is written, the unfinished export is removed and your run is left as it was. See [What an export contains](privacy-and-files.md#what-an-export-contains).

## How suggestions are made

The suggestion rules read the adult segments, the child's utterances, the conversations, the word counts and the turn codes in the ITS file. Within a conversation, they look for a turn by someone else that ended at most five seconds earlier. LENA's own turn codes count first; otherwise, who spoke just before decides.

- An adult turn next to a child turn suggests child-directed speech.
- A turn between a woman and a man suggests adult-directed speech.
- When the evidence disagrees, or there is none, the label stays unknown.

Two FAN turns, or two MAN turns, are not treated as two people. Overlapping adult segments keep an unknown label. The rules adapt the project's MATLAB analysis and include all conversation types. They are rules to be checked, with no confidence score, and they never suggest valence or arousal.

## Measurements

When **Refine adult boundaries using Praat pauses** is on, ADELA uses Praat's [silence analysis](https://www.fon.hum.uva.nl/praat/manual/Sound__To_TextGrid__silences____.html). It cannot tell speech from other sounds.

| Setting | Value |
| --- | --- |
| Silence threshold | 25 dB below the local maximum |
| Shortest silence | 250 ms |
| Shortest sounding part | 120 ms |
| Padding at the boundaries | 30 ms, within the original segment |
| Pitch range for adults | 60 to 600 Hz |

Each run saves the duration, the level in dBFS, the mean and range of the pitch and the voiced share of every interval in `acoustics.csv`. dBFS is a digital level, not a calibrated sound pressure.
