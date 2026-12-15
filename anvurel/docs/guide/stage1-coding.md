# Stage 1 coding

In Stage 1 you label the adult speech in whole conversational blocks: who is speaking, whether the speech is addressed to a child or an adult, and how good the boundaries are. You do not change the LENA segmentation, and you do not label emotions.

Your supervisor gives you a project folder and your coder ID. To practise first, choose **Practice coding with sample blocks** on the Start page.

## Open your blocks

1. Choose **Start coding** on the Start page, then **Open project** at the top left of the **Stage 1 coding** tab, and choose the Stage 1 project folder your supervisor gave you. **File > Open Stage 1 project…** does the same. Open the project again each time you start ADELA.
2. Choose your **Coder ID** next to **Open project**.
3. The list shows the blocks assigned to you, practice blocks first, and how many targets of each you have coded. Use **Show** and the family filter to narrow the list.

## Code a block

![The Stage 1 coding tab with a practice block selected, its numbered targets, the waveform and the coding form](../images/coding.jpg)

The numbers in the picture match the steps below. On a small screen, such as a laptop, scroll down with the mouse wheel or the scroll bar at the right to reach the form and **Submit and next target**. Pressing Tab also scrolls to the next field.

1. Select a block and choose **Play whole block**. Listen to the whole block before you label anything: it tells you who is talking and to whom. The form unlocks when the block starts playing.
2. Select a numbered target. **Play target** plays it alone; **Play target with context** adds the context seconds before and after.
3. Fill in the form:
   - **Speaker**: FAN, MAN, or JUNK with a reason.
   - **Register**: CDS, ADS, or JUNK with a reason.
   - **Addressee**: child, adult, pet, self or unclear. It is required in gold-standard blocks and optional elsewhere.
   - **Boundary**: B0 (fine), B1 (minor issue), B2 (needs correction) or B3 (unusable). B1 to B3 need at least one reason, such as **truncated start** or **noise**.
   - **Confidentiality**: not sensitive, sensitive or uncertain, and notes if needed. Do not write sensitive details in the notes.
4. Choose **Submit and next target**. ADELA saves the label and selects the next target you have not coded. If something is missing, the message lists each item.

Follow your project's coding manual for every decision. Rest the pointer on a boundary reason to see a short description.

## Blind and assisted blocks

In a **blind** block, the LENA label and the suggestion stay hidden until you submit the target, so they cannot influence you. In an **assisted** block they are shown and filled into the form for you to check and correct. The block list shows which mode each block uses.

## Changing a label

Select the target again, change the form and submit it. The new label replaces the old one in the results, and the old one stays in your label file, so nothing is lost.

## Where your labels go

Your labels are saved in the project's `labels` folder, in a file named after your coder ID, as soon as you submit each target. There is nothing else to save. Each label records the times, the mode, your choices, how long you took and the ADELA version.
