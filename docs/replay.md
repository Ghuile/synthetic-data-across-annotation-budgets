[Back to the review](../README.md) · [Explore without Python](guide.md)

# Reproduce the calculations offline

The [supplement](../supplement/Synthetic_Data_Across_Annotation_Budgets_Supplementary.pdf) and [summary table](../companion/results/r8_strata.csv) are ready to read. Use this guide if you want to recalculate the results from the extracted observations.

## Prepare a clean copy

Download the repository with **Code → Download ZIP**. Extract it once to a short local path. Keep hidden files, including `.python-version` and `.gitattributes`. Open a terminal in the folder that contains `replay.py`, `companion`, `supplement` and `sensitivity`. Leave room for the extracted files and a new build. About 500 MB free is a comfortable allowance.

The frozen analysis requires **CPython 3.13.0 exactly**, with assertions enabled. It uses only the standard library. You can disconnect from the network after downloading the files and preparing the interpreter.

### Windows PowerShell

```powershell
py -3.13 --version
py -3.13 -B replay.py
```

### macOS or Linux

```sh
python3.13 --version
python3.13 -B replay.py
```

Check the version before running the second line. If `python --version` prints `Python 3.13.0`, you can use `python -B replay.py` on any platform. A command that selects the 3.13 series may select another patch version. In that case use the path to a separate 3.13.0 interpreter. Keep your usual Python installation intact.

## What to expect

For a download check only, run `python -B replay.py --check`. It verifies the file hashes and the stored results without recalculating them. The complete run also performs the following checks.

| Step | Successful result |
| --- | --- |
| Check the analysis snapshot | 279 files match the inventory, plus the inventory itself |
| Recalculate from the data | 84 tests pass and 114 outputs match the stored hashes |
| Cross-check the analysis | The separate calculation reports `PASS` for the individual comparisons |
| Export the tables and figure | 22 display files appear in `companion/build/displays/` |
| Recalculate the coverage check | 35 paired scores reproduce all 17 first-pass rows and the alternative 55/58 tie result |

The final line starts with **Replay complete. All 114 outputs match.** The new CSV and JSON files are in `companion/build/reproduction/`. Compare `r8_strata.csv` there with [the included copy](../companion/results/r8_strata.csv).

The run also writes `companion/build/reproduction.run.json`. It can contain local paths, computer details and timing. Keep that file private. A replay generates the display inputs. Typesetting the article and supplement is outside its scope.

## Run only the sensitivity analysis

Use the repository root and the same interpreter.

~~~sh
python -B sensitivity/check.py
~~~

This reads the stored primary results and prints both sets of counts. After a full replay you can point it at the fresh outputs with the following command.

~~~sh
python -B sensitivity/check.py --results companion/build/reproduction
~~~

The [two later reports](../sensitivity/README.md) provide a separate coverage check. The 114 outputs in the original numerical snapshot retain their checksums.

## If a step stops

| Message or symptom | What to do |
| --- | --- |
| Wrong Python version or command missing | Locate CPython 3.13.0, check its version, then use that same executable in both commands. |
| Assertions disabled | Omit `-O` and `-OO` and unset `PYTHONOPTIMIZE` in this terminal. |
| Missing, changed or unexpected file | Extract a fresh download with all hidden files. Editors, spreadsheet applications and desktop metadata can change the snapshot. |
| Existing build folder | Keep the old run and start from another extraction. The launcher refuses to overwrite previous work. |
| Path or link error | Choose a regular local folder with a short path, outside linked or synced directories. |
| Results disagree | Keep the error and the original files. Check the edition, Python version and hashes. A run with `--exploratory` cannot verify the published numbers. |

For a manual run, start with the five commands in the [technical README](../companion/README.md#run-offline) from inside `companion/` in a fresh copy. The public launcher runs those commands and checks the outer files before and after. The historical repository name in the locked configuration records the project’s origin. You need no access to that repository.
