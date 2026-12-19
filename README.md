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
It is not a checkout emulator: case collisions, normalization, total path
length, Git-specific worktree conflicts, and custom filesystems are outside scope.

On [SandBase main d56805b](https://github.com/sandbaseai/sandbase/tree/d56805b0e08ca3710eb1f2963fa5b6c4da4d6644),
it finds the four generated names containing a colon described in [issue #10](https://github.com/sandbaseai/sandbase/issues/10).
Git for Windows independently rejected the first in a dry run
(`git read-tree -n -m -u HEAD`); the no-checkout clone's index stayed empty.
The script does not change catalog IDs or rename any files.

Run the five Git-backed tests with `python -m unittest -v`.
