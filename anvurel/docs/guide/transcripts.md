# Transcripts

A timed transcript links text to the audio of a run. It helps you find and check speech; it does not change any label.

![Review > Transcript with import and local generation controls and made-up timed text](../images/transcript.jpg)

## Import a transcript

**Review > Transcript** reads JSON from Whisper, SRT or VTT files.

1. Open the run the transcript belongs to.
2. Choose whether the transcript's times count from the start of the excerpt or from the start of the original recording. ADELA converts original times using the excerpt's offset.
3. Choose **Import JSON, SRT, or VTT** and the file.

Text that crosses the edge of the excerpt is clipped and flagged for checking.

## Make a draft transcript on this computer

ADELA can transcribe speech with a local speech model. The audio never leaves the computer.

1. Choose a model: `tiny`, `base` or `small`. Larger models are slower and usually more accurate.
2. Enter the language as `auto` or a code such as `en`.
3. The first time, select **Allow model download** so ADELA can fetch the model. Afterwards it is stored on this computer, and you can leave the box cleared.
4. Choose **Generate transcript**. It runs in the background; **Stop transcription** stops after the current step and keeps the previous transcript.

When ADELA runs from the source folder rather than the installer, run `setup_transcription.cmd` once first to install the speech component.

## Use the transcript

- Select a line and choose **Play text segment** to hear exactly that span.
- **Show matching annotation** selects the candidate that overlaps the line the most.
- Text that overlaps the current candidate also appears in **Review > Guided review**.

A line that covers several candidates appears with each of them; it does not mark where words begin or end.

## Check before you rely on it

A transcript is a draft. Listen to check its words and timing. Saved text belongs to one exact excerpt: if the audio changes, make or import the transcript again. Importing or generating a transcript never changes the speaker, emotion or approval labels.

When you export, the text of a line is included only if the whole line falls inside one approved clip. See [What an export contains](privacy-and-files.md#what-an-export-contains).
