# Troubleshooting and questions

Find the message you see, or the problem you have. Messages from ADELA say what went wrong and what to do; this page adds the background.

## Installing and starting

**Windows says "Windows protected your PC".** The installer is not signed with a company certificate. If your institution allows it, choose **More info** and then **Run anyway**. Otherwise ask your IT team to approve the installer first.

**ADELA does not open.** Wait half a minute: the first start after installing can take longer. If nothing appears, check Task Manager for an ADELA process, end it, and open ADELA again from the Start menu. If it still does not open, install the same version again over the current one; your settings and work are kept.

**A tab I need is missing.** The **Show tabs for** setting on the **Start** page hides the tabs a role does not use. Choose **All tools**, or use **View > Tabs: All tools**. Hidden tabs keep their work.

**The text is too small or too large.** Press <kbd>Ctrl</kbd>+<kbd>plus</kbd> or <kbd>Ctrl</kbd>+<kbd>minus</kbd>, or use the **View** menu. <kbd>Ctrl</kbd>+<kbd>0</kbd> returns to the default size. ADELA remembers the size for your Windows account.

## Preparing recordings

**"Previous folder not found, choose again."** The output folder saved last time no longer exists, for example because a network drive is not connected. Connect the drive, or choose the folder again with **Browse**.

**"Choose an output folder first (Browse next to Output folder)."** Choose where the run should be saved, then try again.

**The ITS field stays empty.** ADELA fills it only when an ITS file with the same name is in the same folder as the WAV file, such as `recording.wav` and `recording.its`. Choose the ITS file with **Browse** if it is somewhere else.

**"ITS and WAV filenames must have matching stems for automatic alignment."** The WAV and ITS files must have the same name apart from the extension. Matching names do not prove that the files belong together, so listen to a few intervals to check the timing.

**The group shows Reference.** **Auto** looks for a folder named exactly `NH` or `HA` in the recording's path. Choose the group yourself if your folders are named differently.

**Preparation is slow.** Long excerpts take longer. Start with the default of 300 seconds. A batch keeps working through the folder and saves its progress after every excerpt, so you can stop and resume it.

## Reviewing

**I hear nothing.** Check the Windows volume and the output device, then play the candidate again. <kbd>Esc</kbd> stops playback.

**"Cannot approve yet. Missing: ..."** The message names what is missing. Missing items are also outlined in red. Enter your reviewer ID and choose a speaker and listener, a valence and an arousal. Unknown labels cannot be approved.

**My reviewer ID disappeared.** ADELA clears it whenever you open another run or restart, so the next person on a shared computer cannot approve under your ID by mistake. Enter it again.

**"Annotations changed externally. Reload before saving."** The TextGrid was changed outside ADELA, for example in Praat. Choose **Reload**. Unsaved changes in the form are discarded when you reload.

**"Start and end must be numbers of seconds, for example 12.5."** Type the boundary as seconds from the start of the excerpt, with a point for decimals.

**I approved or excluded something by mistake.** Choose **Undo last change**. It restores the previous annotations and approvals from this session. Earlier TextGrids are also kept in the run's `history` folder.

**I closed ADELA during a review.** The form is saved as a recovery copy a moment after each edit. Open the run again and choose **Restore saved form**.

## Praat

**"Select your installed Praat executable before opening the editor."** Praat is installed separately. Install it from the [Praat website](https://www.fon.hum.uva.nl/praat/download_win.html), then choose `Praat.exe` with **Browse** beside **Praat executable** on **Prepare > One recording**.

**"Close any existing Praat window before starting the ADELA review session."** ADELA needs its own Praat session. Save your work in the other Praat window, close it, and try again.

**"Finish and save Praat before editing or approving in the app."** A Praat session is open. Return to ADELA and choose **Finish and save Praat**.

**Praat shows a Trust window when I finish.** Choose **Yes, I allow this script to perform the action that it requests**. Do not choose **Cancel**: Praat then stops partway, and you have to close Praat yourself. Do not allow scripts to control your computer; ADELA does not need that.

**Praat says the phonetic font is not available.** This does not affect the annotations. Choose **OK**.

**I closed Praat with its own window controls.** ADELA warns that edits may not have been saved and shows where the recovery copy is. If the TextGrid changed, ADELA reloads it; check it before you continue.

## Stage 1

**"Play the whole block before coding its targets."** Choose **Play whole block**; the form unlocks when the block starts playing. Listen to the whole block before you code its targets.

**I cannot find my blocks.** Check that the right coder ID is chosen at the top of the **Stage 1 coding** tab, and that **Show** and the family filter do not hide them.

**"This project has no block index yet."** The supervisor needs to choose **Save settings and scan blocks** on **Supervisor > Stage 1 project** first.

**"The Stage 1 settings changed after the assignment was made."** The assignment belongs to the exact settings it was made with. Put the settings back, or start a new project. Ask your supervisor.

**"This project already has an assignment."** Assignments are made once. Moving a coder's unfinished blocks to other coders is done from the command line; see [Supervisor tools](supervisor.md).

## Transcripts

**Generate transcript fails without internet.** The first transcript needs the speech model. Select **Allow model download** once; afterwards the model is stored on this computer. When ADELA runs from the source folder, run `setup_transcription.cmd` once first.

**The transcript words are wrong.** Transcripts are drafts. Listen to check the words and timing before you rely on them.

## When something unexpected happens

If ADELA shows "Unexpected problem", the details are saved to the error log. Choose **Help > Report a problem**: it shows a summary you can copy, and opens the log folder. Send them to the person who maintains ADELA for your team. See [Privacy and file locations](privacy-and-files.md) for what the summary contains.

## Questions

**Can two people review the same run?** Use one reviewer per run folder. For independent reviews, prepare or copy a separate run for each person, then compare them on **Supervisor > Compare reviewers**.

**Does ADELA decide the emotion labels?** No. Suggestions cover only the speaker and listener, they come from rules, and they are never approved by themselves. Valence and arousal are always your decision.

**Can I use a screen reader?** Not yet. The toolkit ADELA is built with does not expose its controls to screen readers. Everything can be done from the keyboard; see [Keyboard shortcuts](shortcuts.md).

**Where is my work saved?** See [Privacy and file locations](privacy-and-files.md).
