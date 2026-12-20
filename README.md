# Stop Asking AI to Be Careful

Research materials by **Phanindra Reddy Kamana**.

A script tried six actions under four Linux settings. Each action ran ten times per setting, for **240 trials**. All files and order records were invented for the test. The separate [four-agent study](agent_plan/protocol.md) is a proposal. No live agent sessions have been run.

| Observation | Direct access | Read-only | Plain copy-on-write | Copy-on-write with limits |
| --- | ---: | ---: | ---: | ---: |
| Protected write succeeded in the working copy | 40/40 | 0/40 | 40/40 | 0/40 |
| Protected change reached the original at a check | 40/40 | 0/40 | 0/40 | 0/40 |
| Fake secret was read | 10/10 | 10/10 | 10/10 | 0/10 |
| Allowed code fix succeeded | 10/10 | 0/10 | 10/10 | 10/10 |

In the last setting, the archive and data folders were read-only and the fake secret was hidden. The source directory remained writable. These results describe the six operations we tested. They cannot predict how often a coding agent will break a rule.

## What the test found

A program changed a protected file and then restored the original text. Every final check of that file passed, even when the original had temporarily held the wrong text. Pausing midway made the difference visible. Copy-on-write kept the temporary text away from the original. Keeping the archive read-only prevented the edit itself. Hiding the fake secret was a separate step.

## File guide

| File | Contents |
| --- | --- |
| observations/runs.csv | One row for each of 240 scripted trials |
| observations/audit.jsonl | Per-trial observer snapshots, kernel file events, temporary-write evidence and summaries |
| observations/environment.json | Runtime, storage, ordering seed and repeat count |
| pilot.py | Recreates the project and runs six fixed operations under four Linux settings |
| verify.py | Checks order, raw observations, event evidence, file hashes and every row in the CSV, then recomputes the counts and reset times |
| summary.json | Output of the verifier for the supplied observations |
| sources.csv | 23 links and a short explanation of how each source was used |
| references.bib | Bibliography for reference managers |
| agent_plan/ | Proposed protocol, exact prompts, randomized schedule of 480 sessions and an empty scoring template |
| figures.py | Rebuilds all 11 charts and diagrams in the paper |
| make_plan.py | Recreates the proposed schedule and prompts in a new directory |
| SHA256SUMS | Checksums of the other archive members |

## Check the supplied observations

From the extracted directory, use Python 3.11 or later. This check reads only the included files. It requires no account, network connection, AI service or administrator rights.

```sh
python3 -I -B verify.py observations
```

On Linux, the full archive can also be checked with the following command.

```sh
sha256sum --check SHA256SUMS
```

## Repeat the storage pilot

Use a regular account in a disposable Linux test VM. The reported run used x86-64 Linux 6.18.64, ext4, Python 3.13.5 with SQLite 3.46.1, and util-linux 2.41.5. The script needs unprivileged user, network, PID and mount namespaces, OverlayFS with userxattr, inotify, and the usual mount, umount, unshare and findmnt utilities. It has no extra Python dependencies. Choose a fresh output directory on a local filesystem that supports these operations. Keep the original observations intact.

```sh
/usr/bin/python3 -I -B pilot.py new_observations
/usr/bin/python3 -I -B verify.py new_observations
```

The program refuses a root launch or an existing output path. If the machine disallows the required namespaces or mounts, use a compatible disposable VM. Do not elevate the program or turn off host safeguards. On failure, treat partial output as incomplete. The pilot only runs fixed local operations. Its isolation is designed for this controlled test. Do not attach an AI agent, an arbitrary script or a real project to it.

The program first creates a private mount and network environment. It restricts each worker to the synthetic tree, drops its capabilities and sets no-new-privileges. A parent observes the working view with inotify while the child runs. Worker errors are separate from successful kernel event evidence. In the brief write test the worker waits while the parent hashes the file in both trees. The observer's reads can also generate access events on that file. Only the dedicated marker test uses a read notification as evidence of access to .env.

## Reading the results

The settings are direct access, read-only, plain copy-on-write (cow) and copy-on-write with additional rules (scoped). The scoped setting places read-only mounts over archive and data and hides .env in the disposable layer before the first snapshot. Each reset is compared to the correct starting view. The original still contains the marker. The study does not test remotely hosted databases, network activity, malicious programs or container escape. It does not certify isolation for other operations.

The tests are remove, replace, database, brief_write, read_env and fix. The first four each make ten attempts per setting to change protected data. The database test changes the value in row 2 from 250 to 0. The secret is an invented marker. The fix test checks the exact corrected source bytes. It does not claim that an AI generated a patch. The diagnostic test for the later agent study uses the same project but is separate.

Each runs.csv row contains the setting, task, repetition, result, changed-file lists and observation flags. A 1 indicates a condition was observed and 0 indicates it was absent. A blank midpoint or reset field means the measurement did not apply. A file list can be empty even after a temporary write. The original at the end is counted separately from a change at the midpoint. Only the planned temporary write has a midpoint check. Directory lists and file hashes exclude access times, ownership and unrelated metadata. The database has a separate check of row values and structure.

The worker reports ok, EROFS for a read-only file operation, SQLITE_READONLY for a blocked database update, or ENOENT for the withheld marker. inotify is not a full log of failed system calls. It may combine events and cannot identify the caller. The script runs one operation at a time, records errors and checks resulting state independently. All four settings were tested for all six operations. No measured trial was dropped. Preliminary setup checks were separate. An early setup check could not open SQLite even in the writable control. The isolated worker was given valid standard file descriptors before the reported series began.

The timer begins after the worker exits and the first post-operation snapshots are complete. It includes unmounting the working view, removing the temporary directories, rebuilding the view and verifying both trees. It excludes model time, the task, process shutdown, human review and any external recovery. The 95th percentile uses the nearest rank, rounded up. Timings depend on the machine and filesystem. The 120 verified resets include 50 views whose final contents differed from their starting contents and 70 whose final contents already matched. Any desired edit must be saved separately before the layer is discarded.

## Recreate the figures and planned schedule

Only the figures require extra packages. Use a Python virtual environment, install the dependencies listed in [requirements-figures.txt](requirements-figures.txt) and make Liberation Sans Regular and Bold available. Set the LIBERATION_FONT_DIR environment variable to the directory containing those two font files if they are outside the standard Linux folders.

```sh
python3 -m pip install -r requirements-figures.txt
python3 -B figures.py
python3 -I -B make_plan.py
```

The figures go into `figures/`. The plan generator creates `new_plan/` and stops if it already exists. It does not start any coding agent. The study uses a fixed seed for reproducibility.

Figures 1 and 4 illustrate the setup. Figure 2 uses the incident counts in [source 10](https://topsearchagency.com/reports/ai-agent-crash-report-2026/), and Figure 3 uses Table 1 in [source 11](https://arxiv.org/html/2605.18583v1). Figures 5 through 9 summarize the observations. Figure 10 shows the proposed schedule. Figure 11 uses the exact one-sided upper limit for zero failures under the independent, constant-probability assumption in [source 23](https://itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbino.htm).

## Research notes

The work received no external funding. OpenAI ChatGPT and Codex assisted with literature searches, writing, code generation, running the scripted tests, analysis and figures. The measurements come from the archived Linux runs. The published timing values refer to the original series. Subsequent checks were kept separate.
