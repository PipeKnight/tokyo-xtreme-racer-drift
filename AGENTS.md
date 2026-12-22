# WSL builds

For WSL builds, sync sources and generated inputs into a project workspace under `$HOME` (e.g. `rsync -a`). Configure, build and test there, with build directories, intermediates and Cargo `--target-dir` on the native Linux filesystem. Avoid `/mnt/c` paths, including symlinks and cached paths. Copy only verified final artifacts back to C:. Remove obsolete WSL build directories after checking for active use and unique data.
