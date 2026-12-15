# Change history

## Version 3.4.1

The Stage 1 coding tab scrolls, so the coding form and **Submit and next target** can be reached on a small screen, such as a laptop. Use the mouse wheel or the scroll bar; pressing Tab scrolls to the next field. In a taller window the tab fills the window and the block lists grow, as before.

## Version 3.4.0

Fewer tabs. The nine tabs are now five: **Start**, **Prepare** (One recording, Whole folder), **Review** (Guided review, Table and Praat, Transcript), **Stage 1 coding** and **Supervisor** (Stage 1 project, Compare reviewers). A tab's pages show as a second row of tabs. **Create assignment**, **Review queues** and **Agreement report** moved from the coding tab to **Supervisor > Stage 1 project**, so the coding tab holds only what a coder uses. With **Show tabs for**, a pilot reviewer sees Prepare and Review, and a coder sees Stage 1 coding. A saved choice carries over. Each path on the Start page has one main button and links for the other ways in, and its text wraps to the card, so nothing is cut off in a small window.

Help and a user guide. The user guide, in `docs/guide`, explains every screen step by step, with a glossary, keyboard shortcuts, troubleshooting for common messages, and a page on privacy and file locations. It is installed with ADELA and opens in the web browser without an internet connection, with a search box (press /). F1, or **Help for this screen** at the top right, opens the guide at the page for the current screen. Resting the pointer on any button or check box explains it. The quick start text file is replaced by the guide.

Practice material: **Try a practice recording** on the Start page opens a one-minute recording of generated tones in Guided review, and **Practice coding with sample blocks** opens a small Stage 1 project of generated tones with coder C01 chosen. Practice files are kept apart from study work.

**Help > Report a problem** shows a summary of the version, computer, settings and most recent errors, with the user's folder names hidden, to copy and send to the maintainer.

Coders can open a Stage 1 project from their own tab with **Open project**, or **File > Open Stage 1 project**, so a coder who sees only the Stage 1 coding tab no longer needs the supervisor's tab. The About window says "formerly ANVUREL".

## Version 3.3.0

The application is renamed ADELA (Adult-Directed and child-directed Emotion Labeling Assistant), formerly ANVUREL. The window, menus, help, program file, installer and Start menu shortcut use the new name. The installer updates an existing ANVUREL installation in place and removes its old program file and shortcuts. Saved settings, runs, logs and the speech model stay in `%LOCALAPPDATA%\ANVUREL`, so nothing needs to be moved. The source folder and branch keep the name `anvurel`.

## Version 3.2.1

Keyboard and contrast. Buttons, fields, lists and checkboxes show a clear focus outline, and choice buttons a thicker one. Enter presses the focused button (Ctrl+Enter still approves), the arrow keys move between the choices of one label without choosing, Ctrl+Tab moves between tabs, Alt+F, Alt+V and Alt+H open the menus, and a list gets a current row when it receives the focus. Opening a tab from the start page puts the focus on its first control. The edges of fields, buttons and checkboxes are darker, to at least 3:1 against the background. A focused drop-down list no longer hides its value in white text. The keyboard shortcuts window lists the new keys.

## Version 3.2.0

ANVUREL opens on a Start page with three paths (pilot review, Stage 1 coding, supervisor tools), each listing its steps and opening the right tab. **Show tabs for** hides the tabs a role does not use and is saved per user. A menu bar adds File (start page, open run, exit), View (text size, tabs by role) and Help (quick start on F1, keyboard shortcuts, About).

Text is sharp on high-resolution displays: the application declares itself DPI aware and scales its window, column widths and text wrapping to the Windows display scale.

The Stage 1 agreement report opens as tables, one row per dimension and one per coder pair, for all, blind or assisted coding, each shaded and labelled with its Landis and Koch strength band, with a button to open the report folder.

Block statistics plots: CDS share is shown among targets with a known register on a 0 to 100% axis, with the unknown share beside it; rows or lines that a second counting rule would only repeat are drawn once and the title says so; log axes are labelled 1, 2, 5, 10.

Typing a WAV path fills the paired ITS file as Browse does, without replacing an ITS the reviewer chose, and the detected group is shown beside Group.

Unexpected errors are written with their traceback to `logs/anvurel_errors.log` in the data folder, and the message names that file. The code is formatted and linted with ruff, which CI now runs, and setup, CI and the installer build install the exact package versions in `constraints.txt`.

## Version 3.1.0

Every screen shows labels in the same words: Guided review, the Review samples table, the Compare reviewers table and their lists all read "FAN to child", "Neutral", "Low" where the table showed FAN-CDS, 0 and -1. Files keep the codes. The automatic suggestion is a sentence ("Suggested: FAN to child, based on LENA's turn code on this segment ...") instead of internal codes such as LENA_target and FANtoCHN. Stage 1 boundary and confidentiality buttons read "B0 fine" to "B3 unusable" and "not sensitive".

Waveforms in Guided review, Review samples, Stage 1 blocks and Stage 1 coding have a seconds axis, "target" and "context" labels (numbered targets in Stage 1), and a red playhead while audio plays.

The application uses one theme: a blue primary button for Approve and next, Submit and next target and Prepare draft, a 10-point base font that Ctrl+plus, Ctrl+minus and Ctrl+0 change (saved per user), larger rows, and label buttons whose chosen value is tinted, bold and ticked. The second Next button in the Guided review footer is removed; less frequent actions sit in a second row.

Approval and Stage 1 submission no longer open an error dialog for missing items. The missing fields are outlined or labelled in red with a message beside the button, and each mark clears when that field changes.

## Version 3.0.0

Stage 1 coding is added to the application. The **Stage 1 blocks** tab creates a project with its own settings file (thresholds, coder roster, sampling sizes and a random seed), scans the ITS files into a block index, and lists eligible blocks with their targets and context segments. Blocks and segments can be played with or without context. Recordings are only read, and every Stage 1 file records the settings hash.

The **Stage 1 coding** tab collects speaker, register, addressee, boundary and confidentiality labels. The form unlocks only after the whole block has been played. Gold-standard blocks are coded blind; training blocks show the LENA label and the suggestion. Labels are appended to one file per coder and are never rewritten. Review queues list sensitive, uncertain and B2 items.

`assignment.py` samples the gold standard, pilot and practice sets with the project seed and assigns blocks to three coders each with balanced workload and coder pairs, marks blocks for the supervisor's check, and can reassign a departing coder's blocks. `agreement.py` reports raw agreement, Cohen's and Fleiss' kappa, blind and assisted results, and LENA and suggestion confusion tables, and writes the majority export with every vote kept.

## Version 2.5.1

Saved output folders and Praat paths that no longer exist now start blank with a note to choose them again, and preparation asks for an output folder instead of using the current directory. The automated tests write preferences to a temporary file and no longer overwrite the per-user settings file.

Approval errors list the missing items (reviewer ID, speaker and listener, valence, arousal). Boundary errors state the reason: start not before end, outside the excerpt, a fixed outer boundary, or a move that would remove a neighbouring interval.

Excluding an interval asks for confirmation, records the interval and its previous labels in `activity.jsonl`, and moves to the next candidate that still needs review. The review list has an **Excluded** filter. When every candidate is approved or excluded, a message says so instead of returning to the first candidate.

The review list numbers candidates 1, 2, 3 in time order instead of showing TextGrid interval indices; the TextGrid interval number is shown above the waveform.

The `target_16` column of `coverage.csv` is renamed `non_neutral_valence`. It was always `True` for the 16 target combinations with positive or negative valence and `False` for the 8 neutral-valence combinations; only the name changed.

## Version 2.5.0

Stage 1 block statistics: `block_stats.py` scans the ITS files of the in-scope NH and HA families and writes per-block, per-recording and per-family tables, a threshold table and plots for choosing the minimum number of adult utterances per conversational block. Targets are FAN and MAN segments (near-field adults) of at least 600 ms; predicted CDS/ADS counts use the existing interaction rules, for all conversation types and for AICM only. Files are read with streaming XML parsing and in parallel. Recordings are only read; the output folder must be new or empty and outside the data folder.

`read_its` now builds segments through a shared `block_segments` function, so the scanner and the review app give identical suggestions. matplotlib and openpyxl are added to the requirements.

## Version 2.4.1

Approved exports now contain only approved clips and derived records for those clips. Partial transcript cues keep their timing map but omit text that may refer to unapproved audio. Exported manifests contain no source file paths.

Reviewer IDs clear when a different run is opened or prepared. The output folder and Praat executable are saved in a small per-user settings file; reviewer IDs are never stored there.

Praat now writes a completion marker only after its TextGrid save succeeds. ANVUREL backs up the TextGrid before opening Praat, reloads confirmed saves, and warns if Praat closes without confirmation. Error dialogs are raised in front of the application.

## Version 2.4.0

The complete pilot workflow connects preparation, guided review, timed transcripts, reviewer comparison, and approved export. Exports include draft transcript snapshots and clip mappings at audio sample boundaries. A final input checksum check and temporary output folder prevent incomplete exports from appearing as completed work.

The guided screen keeps approval and recovery controls visible on smaller windows. Invalid run selection or an unsavable form leaves the current review in place. Integration checks cover intentional reviewer disagreements, exact audio and transcript timing, changed inputs, and failed output writes.

## Version 2.3.0

Reviewer comparison aligns annotations by time and handles shifted boundaries and split intervals. It reports disagreements, unknown values, approval differences, and descriptive agreement with its denominator. Selected differences link to the first review and exact audio spans. Checksums reject stale reports; exporting a comparison leaves both reviews unchanged.

## Version 2.2.0

Timed transcript drafts can be imported from Whisper JSON, SRT, and VTT or generated locally with an optional speech component. Transcript segments link to exact playback ranges and overlapping annotation intervals. Checksums and timing validation protect against mismatched excerpts; replacement keeps a backup. Model downloads require explicit selection.

## Version 2.1.0

Guided review presents one interval with large label controls, looping, pitch preserving slower playback, and explicit approval. Forms autosave separately for recovery. Session undo restores annotations and approvals together and rejects stale edits. The detailed review table remains available.

## Version 2.0.1

The application is named ANVUREL and lives in the `anvurel` folder. Default outputs are stored under `outputs/anvurel`. Existing annotations and pilot results remain readable.

Installation instructions describe setup on any Windows computer. The workflow screenshots use generated audio and artificial ITS metadata.

## Version 2.0

Batch preparation scans folders for WAV and ITS pairs, infers NH or HA groups from folder names, and supports the first excerpt or all consecutive excerpts. Progress is saved after each job. A batch can stop after the current excerpt and resume without replacing completed runs.

Praat pause analysis can refine imported boundaries. CDS and ADS suggestions use conversation rules adapted from the MATLAB classifier, with the evidence retained for review. Conflicting evidence and uncertain speaker identity remain unknown.

The Praat connection opens a selected interval in a dedicated editor and supports navigation, saving, and reloading. The application prevents its own annotation changes while that editor is active.

Review controls include waveform context, playback, filters, keyboard shortcuts, shared boundary edits, exclusion, and explicit approval. TextGrid backups and activity logs preserve earlier work. Exports recalculate acoustic measurements for the reviewed boundaries.

Valence and arousal are assigned by a reviewer. This version includes no trained emotion classifier or hosted AI service.
