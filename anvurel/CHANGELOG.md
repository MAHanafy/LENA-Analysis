# Change history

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
