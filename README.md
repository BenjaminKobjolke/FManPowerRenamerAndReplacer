# fman rename files extension

rename the currently selected files from [FMan](https://www.fman.io)

# Install

install the plugin by copying the release to

> %AppData%\Roaming\fman\Plugins\User

Or just use the "install plugin" function from within fman and search for FManPowerRenamerAndReplacer

# Usage

Both commands open one window: the inputs on top, below them a live list `old name > new name` that updates while you type. Names that cannot be renamed are marked with ⚠ and the reason. Nothing happens until you click **Rename**.

The two GIFs below show the older prompt-based version; the inputs work the same way, the window is new.

## Rename

![plot](./media/demo_rename.gif)

Select one or more files, press ctrl+shift+p and search for "power rename". With no selection you are asked whether to rename all files in the folder.

Enter a pattern:

- Every run of `#` is the counter, padded to the number of `#`s: `a_##_b` gives `a_01_b`, `a_02_b`, … Text after the `#`s is kept. A number wider than the `#`s is not cut.
- **Counter start** and **Counter step** set the first number and the increment (e.g. start 10, step 10 gives 10, 20, 30).
- Placeholders:
  - `{name}` original name without extension
  - `{ext}` original extension without the dot
  - `{date}` modified date as `2026-12-10`, or `{date:%Y%m%d}` with any [strftime format](https://docs.python.org/3/library/datetime.html#strftime-and-strptime-format-codes)
  - `{folder}` name of the folder the files are in
  - any other `{...}` stays as typed
- The **+** button right of the pattern opens a helper: pick a counter, name, extension, folder or modified date, choose its format (digits, year/month/day/time, separator), see an example from the first selected file, and click **Insert** to put the placeholder at the cursor.
- Extension: the pattern only sets the extension when it ends in a real extension, a dot plus up to 10 letters/digits with at least one letter (`.png`, `.mp3`, `.7z`), or in `.{ext}`. Otherwise the original extension is kept, so `v1.2_##` renames `a.jpg` to `v1.2_01.jpg`.
  - If the extension only differs in case (e.g. `.PNG` to `.png`), your case is applied.
  - If you change the extension to a different type (e.g. `.PNG` to `.jpg`), you are asked once for all files. Answer No to keep the original extensions.

Example: `{folder}_{date:%Y%m%d}_###` renames the photos in `trip` to `trip_20261210_001.jpg`, …

## Replace

![plot](./media/demo_replace_02.gif)

Select one or more files, press ctrl+shift+p and search for "power replace".

Enter the text to search for (prefilled with the first file's name) and the text to replace it with. The search runs over the full name, extension included.

- **Regular expression**: the search is a Python regular expression and the replacement can use groups, e.g. search `(\d+)-(\w+)`, replace `\2-\1` turns `12-abc.txt` into `abc-12.txt`.
- **Ignore case**: matches regardless of upper or lower case.
- An empty search changes nothing, so you can use the window for case changes only.

## Case

Both windows have **Name case** (keep, lower, upper, title) and **Extension case** (keep, lower, upper), applied after the pattern or the replace.

## Conflicts

- Renaming onto a name another selected file still has (e.g. shifting `1,2,3` to `2,3,4`, or swapping two names) works: the files are renamed in two passes through a temporary name.
- A name that already exists and is not part of the selection is skipped, and so are two files that would get the same name. Skipped files are listed after the rename.

## Undo

In fman++ one Ctrl+Z undoes the whole batch. Original fman has no undo for these renames.

## Preview prefix

A `$` at the start of the pattern or the search text used to show a preview. The preview is always live now; a leading `$` is still accepted and ignored (in plain search mode and in patterns).
