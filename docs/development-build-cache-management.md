# How to manage the compilation cache of the development computer

This is a computer space issue when compiling from source. When ordinary users download images or install software upgrade packages, they will not
Generate the entire Rust compilation cache on the computer.

Cargo places the final program and intermediate files in the target/build directory. Intermediate files can speed up the next compilation,
But it does not need to be delivered with the program. Currently, Cargo's automatic recycling mainly covers the downloaded global cache and cannot be used.
Build directory management instead of target. See details [Cargo build cache](https://doc.rust-lang.org/cargo/reference/build-cache.html)
and [Cargo cache configuration](https://doc.rust-lang.org/cargo/reference/config.html#cache).

## Item Retention Rules

1. Daily development uses two sets of caches, the host and ARM, and does not retain a complete set of targets for each submission for a long time.
   Set via project build command `CARGO_TARGET_DIR`, do not modify the global Cargo configuration of other projects.
2. Independent and reproducible verification still uses two sets of isolated temporary targets. After passing the verification, the binary, source code version,
   Put the hash and test records in the independent distribution directory, and then clear the temporary object, delta, Zig and temporary file cache.
3. Daily two sets of caches are checked according to a budget of 20 GiB each, totaling 40 GiB; the budget is exceeded or any related disk is idle
   Below 20 GiB, first stop new builds and list recyclable content. The budget is the maintenance rule for this project,
   It does not mean that Cargo will execute it by itself. The free old cache allows the entire set to be rebuilt, and space checks cannot be avoided by continuously changing disks.
4. Published software, rollback packages, signature data, original models, user calibrations and fixed verification baselines do not belong to the cache.
   The temporary expansion directory during image production should also be separated from the official image, and cleaned according to the list after acceptance.
5. Check the current build lock, process reference, mount point and actual absolute path before cleaning; source code directory, link pointing,
   Neither the unrecognized directory nor the active cache is automatically deleted. There are still programs that the tool depends on in the old directory and should be retained first.
   Or file separately and check the hashes.

## Manually clean up your own Cargo project

In projects that are confirmed to be free, Cargo's own cleanup command can be used. If a shared target is specified,
Must explicitly check which builds it is also used by; cleaning will cause subsequent compilations to regenerate the intermediate files.

```sh
cargo clean --manifest-path /Your source code/Cargo.toml --target-dir /Your private build cache
```

Short-term verification is available `CARGO_INCREMENTAL=0`, reduce the incremental occupation when compiling only once; daily
Just develop a set of incremental caches that you have a budget for. The distribution package should not carry target, build temporary directory or
Maintainer's personal file.

## WSL also needs to check the host disk

After deleting files within Linux, check the Linux available space and the actual drive letter space of Windows respectively.
The virtual disk file may still be large. Reclaiming host space is another maintenance, and ext4.vhdx cannot be deleted directly.

Check the machine before recycling `wsl --version` and `wsl --help`. For example, WSL 3.0.3 used this time
`--manage <Release> --compact` The target distribution will be stopped and an offline check with automatic repair will be performed;
Not suitable as a command to be run silently after each build. You should first end the activity tasks and confirm the maintenance scope, and then
Compare the virtual disk size with the host margin, and recheck key files. See [Microsoft Disk Management Instructions](https://learn.microsoft.com/en-us/windows/wsl/disk-space)
and [Offline checking implementation for native WSL version](https://github.com/microsoft/WSL/blob/15ea3b3846c5f18318722d1381186b2ff6ed72eb/src/linux/init/main.cpp#L2986).

This round of software upgrades will continue to use the upgrade entrance of the existing 27th version, and there is no need to re-create the image for each feature update.
