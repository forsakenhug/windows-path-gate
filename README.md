# Windows Path Gate

Check a Git tree before a Windows checkout, including generated files that a
Linux pipeline can commit but Windows cannot materialize.

~~~sh
git clone --no-checkout https://github.com/example/project.git source
python check_windows_paths.py --repo source --ref HEAD
~~~

Python 3.9+ and Git. No other dependencies and no worktree modification.
JSON reports each offending file or directory once, with the tree ID.
Exit codes: **0** no finding, **1** incompatible names, **2** unreadable input.

Checks [Win32 filename restrictions](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file):
invalid characters, final periods or spaces, and reserved device names.
It also reports sibling files or folders that differ only by ASCII letter case.
It is not a checkout emulator: Unicode folding and normalization, total path
length, Git-specific worktree conflicts, and custom filesystems are outside scope.

On [SandBase main d56805b](https://github.com/sandbaseai/sandbase/tree/d56805b0e08ca3710eb1f2963fa5b6c4da4d6644),
it finds the four generated names containing a colon described in [issue #10](https://github.com/sandbaseai/sandbase/issues/10).
Git for Windows independently rejected the first in a dry run
(`git read-tree -n -m -u HEAD`); the no-checkout clone's index stayed empty.
The script does not change catalog IDs or rename any files.

On [Rumoca 2787eb2](https://github.com/CogniPilot/rumoca/tree/2787eb2164ead48db3f6d5d2efcd86e2241fd5c6),
it reports all six paths across the three pairs in [issue #1062](https://github.com/CogniPilot/rumoca/issues/1062).
The check uses the actual Git tree without creating a checkout. It also detects
two differently-cased directories with different children, which a check of
complete file paths alone would miss.

Run the nine Git-backed tests with `python -m unittest -v`.
