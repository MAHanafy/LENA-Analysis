# Supervisor tools

These tools set up and check Stage 1 coding and compare independent reviews. They are on the **Supervisor** tab, which has two pages: **Stage 1 project** and **Compare reviewers**. To prepare every recording in a folder, see [Prepare a whole folder](pilot-review.md#prepare-a-whole-folder).

## Set up a Stage 1 project

![Supervisor > Stage 1 project with the practice project, its blocks, and the segments of the selected block](../images/stage1.jpg)

A Stage 1 project is a folder that holds the settings, the block index, the coders' labels and the reports. Recordings are only read, and the project folder must be outside the data folder.

1. On **Supervisor > Stage 1 project**, choose **New project** and an empty folder.
2. Choose the data folder (the one that contains the `NH` and `HA` folders) and the participant sheet.
3. Set the minimum number of targets a block needs, the fallback minimum, and the number of eligible blocks below which a family uses the fallback.
4. Choose **Save settings and scan blocks**. ADELA writes `stage1_settings.json` and builds the block index.

The project gets a random seed when it is created. The seed and a fingerprint of the settings are stored with every later file. If you change the settings, scan the blocks again; an existing assignment refuses to load with changed settings.

The block list can be filtered by group, split and family. Selecting a block shows its segments: targets are numbered, and other segments are shown as context. You can play the block, a segment, or a segment with context.

Coders open the project folder in ADELA and choose their coder ID. Each coder's labels go to a separate file in the project's `labels` folder, so several coders can work in the same project folder.

## Create the assignment

The **Coding** row of **Supervisor > Stage 1 project** holds **Create assignment**, **Review queues** and **Agreement report**. **Create assignment** draws the samples once, using the project seed:

- **Gold standard**: the set number of targets in each of the four cells (NH-FAN, NH-MAN, HA-FAN, HA-MAN) from the gold-standard families, with limits per family and per block. A cell that cannot be filled within the limits is reported; the limits are not relaxed.
- **Pilot**: whole blocks from a few training families.
- **Practice**: whole blocks from other training families. Every coder gets all of them, listed first.

Each gold-standard and pilot block goes to three coders (a setting), balancing the work, how often each pair of coders shares a block, and how many blocks of one family each coder sees. Gold-standard blocks are coded blind. Pilot blocks alternate blind and assisted for each coder. A share of the blocks is marked for your check.

If a coder leaves, move their unfinished blocks to coders who are not already on those blocks, from the command line in the source folder:

```powershell
.venv\Scripts\python.exe assignment.py --project "D:\path\to\stage1_project" --reassign C04
```

## Review queues

**Review queues** lists the utterances coders marked sensitive or uncertain, with the blocks they hold back, for the supervisor; and the B2 utterances whose boundaries need correction, for the correction reviewer.

## Agreement report

**Agreement report** opens a window with one row for each dimension (items, all coders agree, pairwise agreement, Fleiss' kappa, mean Cohen's kappa) and one row for each pair of coders, for all, blind or assisted coding. Each row is shaded with its strength band, from slight to almost perfect. Rows where everyone agreed and kappa cannot be computed show **Full agreement**.

The report is also saved in a new folder under `reports`: `agreement.csv`, `confusion.csv`, `majority.csv` (the majority label of each utterance and whether it enters the gold standard), `votes.csv` and `report.json`. Kappa values are for discussion, not a pass or fail rule.

## Compare two reviewers

![A comparison of two made-up reviews with agreement by tier and the spans that still need review](../images/comparison.jpg)

For independent annotation, give each reviewer a separate copy of the prepared run. Then:

1. On **Supervisor > Compare reviewers**, choose the **First review folder** and the **Second review folder**.
2. Choose **Compare reviews**.

The two runs must have the same audio, offset, duration and group. ADELA compares time spans rather than row numbers, so one split boundary does not shift every later comparison. It lists label differences, missing labels, unknown labels and approvals still needed. Boundary matches are reported separately, with a tolerance in seconds (0.05 by default).

Agreement is the share of the shared duration with the same known labels. It describes the labels; it does not measure their accuracy. Missing or shared reviewer IDs produce a warning about independence.

Select a difference to open it in the first review (**Open first review**) or play it (**Play difference**). **Save report** writes `comparison.json`, `differences.csv` and `agreement.csv` to a new folder. Neither review is changed.

## Command line

From the `anvurel` source folder, the same work can run without the window:

```powershell
.venv\Scripts\python.exe app.py --prepare "D:\data\NH\recording.wav" --its "D:\data\NH\recording.its" --length 300
.venv\Scripts\python.exe app.py --batch "D:\data\NH" --group Auto --mode first --length 300 --output "D:\review_output"
.venv\Scripts\python.exe app.py --resume "D:\review_output\batch_ID"
.venv\Scripts\python.exe app.py --export "D:\review_output\batch_ID\runs\run_ID"
.venv\Scripts\python.exe blocks.py --project "D:\path\to\stage1_project"
.venv\Scripts\python.exe agreement.py --project "D:\path\to\stage1_project"
```

`--no-refine` keeps the imported boundaries and `--no-suggest` leaves out the suggestions. `block_stats.py` summarizes the blocks of all recordings to help choose the minimum block size; see the README in the source folder.
