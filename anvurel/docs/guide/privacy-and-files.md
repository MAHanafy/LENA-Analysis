# Privacy and file locations

ADELA works on your computer. Recordings, labels and transcripts are processed locally and are not sent anywhere. The only download is the optional speech model for transcripts, and only after you select **Allow model download**.

## Where ADELA keeps things

| What | Where |
| --- | --- |
| The program | `%LOCALAPPDATA%\Programs\ADELA`. Computers that had an earlier version keep `%LOCALAPPDATA%\Programs\ANVUREL`. |
| Your settings | `%LOCALAPPDATA%\ANVUREL\settings.json`: the output folder, the Praat path, the text size and the tabs you chose. The reviewer ID is never saved. |
| Prepared runs, unless you choose another output folder | `%LOCALAPPDATA%\ANVUREL\automation_runs` |
| Speech models for transcripts | `%LOCALAPPDATA%\ANVUREL\models` |
| The error log | `%LOCALAPPDATA%\ANVUREL\logs\anvurel_errors.log` |
| This guide, as shown in your browser | `%LOCALAPPDATA%\ANVUREL\help` |
| Practice recordings | `%LOCALAPPDATA%\ANVUREL\practice` |

The data folder keeps the name ANVUREL, the application's earlier name, so work and settings from earlier versions carry over. When ADELA runs from the source folder instead of the installer, it uses `outputs\anvurel` in the repository folder.

To open a folder, paste its path into the address bar of File Explorer.

> **Back up your work.** The default output folder may not be covered by your institution's backup. Choose an output folder that is approved for study data and backed up, with **Browse** beside **Output folder** on **Prepare > One recording**. ADELA remembers it for your Windows account.

## What a run folder contains

**Prepare draft** creates one folder for each run. The source WAV and ITS files are only read, never changed.

| File | Contents |
| --- | --- |
| `excerpt.wav` | The audio of the excerpt |
| `annotations.TextGrid` | The three annotation tiers: speaker and listener, valence and arousal |
| `run.json` | Source details, excerpt timing, preparation settings and the audio checksum |
| `suggestions.json` | The suggested labels and the turns they rest on |
| `quality.csv` | Flags for quiet audio, possible clipping, short intervals and an uncertain speaker or listener |
| `acoustics.csv` | Acoustic measurements of each interval |
| `reviews.json` | Approvals and the reviewer IDs that made them |
| `activity.jsonl` | A record of preparation and review events |
| `history` | Earlier versions of the TextGrid, kept when you save |

## What an export contains

**Export approved** writes a new folder with only the approved clips, their labels and approval records, the measurements for those clips, and `coverage.csv`, which counts approved clips in each combination of speaker, listener, valence and arousal.

An export leaves out the full excerpt, the draft TextGrid, the suggestions, the quality flags of other intervals and the original file paths. Transcript text is included only when a whole cue falls inside one approved clip.

## What a Stage 1 project contains

| File or folder | Contents |
| --- | --- |
| `stage1_settings.json` | The project settings, with a random seed |
| `index.json`, `blocks.csv`, `families.csv` | The block index made by **Save settings and scan blocks** |
| `assignment.json`, `selection_manifest.csv` | The samples and the coders assigned to each block |
| `labels` | One file of labels for each coder; a new label is added and never overwrites an earlier one |
| `reports` | Agreement reports, each in a new folder |

Recordings are only read. The project folder must be outside the data folder.

## Reporting a problem

**Help > Report a problem** shows a short summary of your computer and the most recent errors, so you can send it to the person who maintains ADELA for your team. It contains no audio and no labels. Read it before you send it, and remove anything you would not share, such as file names that contain participant IDs.
