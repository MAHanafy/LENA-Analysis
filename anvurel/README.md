# ADELA

> **ADELA has moved to its own repository, [MAHanafy/ADELA](https://github.com/MAHanafy/ADELA), from version 3.4.2.** Releases, the user guide and all new changes are there. This folder is a frozen copy of version 3.4.1 and is no longer updated or built.

Adult-Directed and child-directed Emotion Labeling Assistant. Formerly named ANVUREL; saved settings and work carry over.

Version 3.4.1

ADELA is a Windows desktop application that helps a research team label adult speech in LENA recordings. It prepares short excerpts, imports adult segments from the ITS file, suggests who was speaking to whom, plays each piece of speech, and records the team's labels and approvals. All audio processing stays on the computer.

![The ADELA Start page with three paths: pilot review, Stage 1 coding and supervisor tools](docs/images/start.jpg)

The pictures in this README and the guide show generated tones and made-up metadata, never study recordings.

## What you can do with it

- **Pilot review**: prepare a recording or a whole folder, listen to each adult segment, label speaker, listener, valence and arousal, correct boundaries in Praat, and export only the clips you approved.
- **Stage 1 coding**: code speaker, register, addressee, boundary quality and confidentiality for the targets of your assigned blocks, blind or assisted.
- **Supervisor tools**: set up a Stage 1 project, draw the assignment, review the queues, report agreement between coders, and compare two independent reviews.

## User guide

The [user guide](docs/guide/README.md) explains every screen step by step.

| Page | What it covers |
| --- | --- |
| [Getting started](docs/guide/getting-started.md) | Install, the Start page, practice material, getting help |
| [Pilot review](docs/guide/pilot-review.md) | Prepare one recording or a whole folder, listen and label, the review table, Praat, export |
| [Stage 1 coding](docs/guide/stage1-coding.md) | Open your blocks and code each target |
| [Supervisor tools](docs/guide/supervisor.md) | Stage 1 projects, assignment, review queues, agreement, comparing reviewers |
| [Transcripts](docs/guide/transcripts.md) | Import or generate a timed transcript |
| [Keyboard shortcuts](docs/guide/shortcuts.md) | Every key, by screen |
| [Glossary](docs/guide/glossary.md) | The words used on the screens |
| [Troubleshooting](docs/guide/troubleshooting.md) | What common messages mean and what to do |
| [Privacy and file locations](docs/guide/privacy-and-files.md) | What ADELA keeps, where, and what an export contains |
| [What's new](CHANGELOG.md) | The changes in each version |

## Help inside ADELA

The same guide is installed with ADELA and opens in your web browser without an internet connection.

- **F1**, or **Help for this screen** at the top right, opens the guide at the page for the screen you are on.
- Resting the pointer on a button shows what it does.
- **Try a practice recording** and **Practice coding with sample blocks** on the Start page open generated material, so you can learn without study recordings.
- **Help > Report a problem** prepares a short summary of the computer and the most recent errors for the maintainer. It holds no audio and no labels.

## Install

Get `ADELA-Setup-3.4.1.exe` from the person who maintains ADELA for your team, through the storage location your institution approves, and run it. Python is included. The installer is unsigned, so Windows may show **Windows protected your PC**; if your institution allows it, choose **More info** and then **Run anyway**, or ask IT to approve it first. Praat is optional and installed separately; ADELA uses it only for editing boundaries.

ADELA keeps its settings and logs under `%LOCALAPPDATA%\ANVUREL`. The installer contains no recordings, transcripts or results. See [Getting started](docs/guide/getting-started.md) for details.

## For maintainers

### Release files

GitHub Actions builds the installer on every push to the `anvurel` branch: it checks the code with ruff, runs the automated checks, builds the application with PyInstaller and packages it with Inno Setup. Download the `ADELA-Windows-Installer` artifact, which holds the installer and a `.sha256` checksum file. Compare the checksum with PowerShell's `Get-FileHash -Algorithm SHA256` result before sharing the installer with the team. Actions artifacts are temporary and need GitHub access, so share the installer through the team's approved storage.

### Run from source

Download the [source branch](https://github.com/MAHanafy/LENA-Analysis/archive/refs/heads/anvurel.zip), install Python 3.12 with Tcl/Tk, pip and the Python launcher, then run `setup.cmd` followed by `start.cmd` in the `anvurel` folder. Setup needs internet access and installs the exact package versions in `constraints.txt`, the versions the installer is built and tested with. Each computer needs its own environment; run `setup.cmd` there rather than copying a `.venv` folder. Run `setup_transcription.cmd` once to add the optional local speech recognition.

When run from source, ADELA saves runs under `outputs/anvurel` in the repository folder unless another output folder is chosen.

### Command line

Run these from the `anvurel` folder. The paths are examples.

```powershell
.venv\Scripts\python.exe app.py --prepare "examples\NH\recording.wav" --its "examples\NH\recording.its" --length 300
.venv\Scripts\python.exe app.py --batch "examples\NH" --group Auto --mode first --length 300 --output "review_output"
.venv\Scripts\python.exe app.py --resume "review_output\batch_ID"
.venv\Scripts\python.exe app.py --load "review_output\batch_ID\runs\run_ID"
.venv\Scripts\python.exe app.py --export "review_output\batch_ID\runs\run_ID"
.venv\Scripts\python.exe blocks.py --project "D:\path\to\stage1_project"
.venv\Scripts\python.exe assignment.py --project "D:\path\to\stage1_project" --reassign C04
.venv\Scripts\python.exe agreement.py --project "D:\path\to\stage1_project"
```

`--no-refine` keeps the imported boundaries and `--no-suggest` leaves out the CDS and ADS suggestions. For the Praat integration, see the Praat manual on [calling Praat from the command line](https://www.fon.hum.uva.nl/praat/manual/Scripting_6_9__Calling_from_the_command_line.html) and [scripting an editor](https://www.fon.hum.uva.nl/praat/manual/Scripting_7_1__Scripting_an_editor_from_a_shell_script.html).

### Automated checks

```powershell
.venv\Scripts\python.exe -m unittest discover -s . -p "test_*.py" -v
```

The checks cover draft recovery, approval undo, playback, transcript offsets, reviewer comparison, the whole preparation to export workflow, Stage 1 indexing, assignment, coding and agreement, the user guide's links and search, help for each screen, hover tips and the practice material. They establish software behavior; transcript accuracy, annotation agreement and time savings still need assessment by researchers. Running the checks on a computer where ADELA is used replaces the saved output folder and Praat path with test folders, so confirm both settings in ADELA afterwards.

The guide is written in Markdown in `docs/guide`. When the guide is opened, ADELA turns it into HTML pages with a search index in the `help` folder of its data folder, rewriting only pages that changed. Keep links relative, so they work both on GitHub and in the installed copy; the checks fail on a broken link or section.

### Stage 1 block statistics

`block_stats.py` summarizes the conversational blocks in the LENA recordings so the team can choose the minimum number of adult utterances a block needs before it is sampled for Stage 1 coding. It reads ITS files only; audio is not needed and the recordings are not changed. It is part of the source download, not the installer.

A block is an ITS conversation. A target is a FAN or MAN segment (a near-field adult) of at least 600 ms. Predicted CDS and ADS counts use the same rules as the review suggestions, once for all conversation types and once for AICM conversations only. LENA does not create adult segments shorter than 600 ms, so in practice every FAN and MAN segment is a target.

```powershell
.venv\Scripts\python.exe block_stats.py --data "F:\SynologyDrive\LENA Project\Cougar_union" --participants "..\Meetings\Participants.xlsx" --out "..\outputs\block_stats"
```

The data folder holds the `NH` and `HA` folders. Only families listed as NH or HA in the participant sheet are read; other folders are listed in `run_log.txt`. The 14 gold-standard families are fixed in the script and marked `GS`; all others are marked `training`. The output folder must be new or empty and outside the data folder. It receives:

- `blocks.csv`: one row per block with its type, times, FAN and MAN counts and speech time, speech density, and predicted CDS, ADS and unknown counts among targets.
- `recordings.csv` and `families.csv`: the same counts totalled per recording and per family.
- `thresholds.csv`: for minimum counts of 5, 10, 15 and 20 utterances per block, the eligible blocks per recording and per family, families with few eligible blocks, targets, FAN and MAN shares, and predicted CDS share. Rows are given for all families, NH, HA, gold standard, training, and each group by split.
- `segment_durations.csv` and PNG plots of blocks per recording, utterances per block, block duration, segment duration, and CDS share by threshold. The CDS share is the share of targets with a known predicted register, on an axis from 0 to 100%, with the unknown share drawn beside it. When the 600 ms counting rule gives the same values as counting every utterance, the plots show one set and say so in the title.
- `run_log.txt`: inputs, skipped folders, and any files that could not be read.

Use `--jobs` to set how many files are read in parallel. A full scan of 685 recordings takes about a minute.

### Stage 1 records

Labels are appended to `labels/<coder>.jsonl` in the project folder. Each record keeps the LENA times and label, the predictions, the mode, the coder's choices, a 3-code boundary view (B2 and B3 combined), the seconds spent, the settings hash and the application version. Coding a target again adds a new record that supersedes the earlier one; earlier lines are not changed.

In `majority.csv`, a dimension has a majority value when at least two coders agree and there is no tie. An utterance enters the gold standard only with a majority for speaker, register, and speaker with register, and when nothing holds it for confidentiality review. `agreement.csv` gives, for speaker, register, addressee, boundary (4 and 3 codes) and speaker with register, the share of items on which all coders agree, pairwise agreement, Cohen's kappa for each coder pair, and Fleiss' kappa for items coded by the full number of coders, for all items and separately for blind and assisted coding. Kappa values are for discussion and are not a pass or fail rule.
