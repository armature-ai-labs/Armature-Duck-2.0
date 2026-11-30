# A7Z central control front-end integration

Connect the approved v18 page structure to the original Studio's Preact, WebSocket, authentication and business interfaces. The installation package only updates `web/` Change file for does not install backend, model, development simulator or native state.

2026-11-09 Installed to `cubie-XXXX`: <http://BOARD_IP:8000/>, release version `20261109-console1`. Only the frontend is updated, Studio/robotd's PID, backend, binaries and calibration digest are unchanged. The user confirms that it is currently only supplying power to the main control and not connecting the servo; this time `--static-startup`, the physical object has not been verified for unloading force, standing or walking.

Old web page backup:`/opt/microduck-studio/console-backups/20261109T024849766301Z-c5f27ff2b853/`. The installation results are local `artifacts/deployment-20261109.json`, see the verification range [VERIFICATION.md](VERIFICATION.md). Board capabilities that are not installed or turned off still appear as unavailable.

## Catalog and Baseline

- `web/`: Versionable front-end change files, not full Studio.
- `baseline-web.json`: Full vanilla front-end SHA256 fixed on export. The path starts with `web/` Beginning; the original model summary is also retained for comparison, but the model does not enter the payload.
- `deleted-web.json`: Only generated when the original file is actually deleted, the content is a web relative path list; sparse `web/` The absence of a file in does not mean deletion.
- `prepare_console.py`: Rebuild the complete local workspace from the specified upstream commit and two A7Z patches, and then overlay `web/`.
- `workspace/`: Ignore workspaces, original digests, and native forensics; do not package.
- `package_console.py`: Export, generate manifest, verify payload, and generate reproducible compressed package.
- `install_console.py`:Default preview; explicit `--apply` Just install or roll back.
- `run_dev.py`: Fixed the local simulation hardware joint debugging entrance and not packaging.
- `artifacts/`: Ignore packages, simulation running status and logs, and do not submit to Git.

The source commit is `f682b7bd30d1ef4e6f931db16406b340d4d54fec`, and then apply the upper-level directory's `a7z-readonly-studio.patch`, `a7z-disabled-configd-pad.patch`. Existing patches are included `configd none`, 500 ms readback validity period, and 10 Hz cached query fixes, no longer overwriting old installation archives or uninstalled tracking backends.

Both rebuilds and real installs check the following A7Z backend digests; they are not part of the frontend payload, and the installer does not overwrite them:

```text
studio/pad.py     27bbe0ae137b6e827f5b1d1b8a40a62ae57e670b19d9c36cc498ca884eaf2b5f
studio/robotd.py  8f3f4412901756fdd29fb6305b89421cbf1a9fa45e33df73e413faaef69c2750
studio/state.py   fba77fae1068faed81267bd86687e81bf6851a62e93d1ce860d4ede61fc38c77
```

## Reconstruction and local joint debugging

Using Python 3.13. The following command is executed from the root directory of the repository;`source_repo` It is the root directory of the repository containing upstream submissions, not the `software/studio` Subdirectory.

```sh
cd radxa-cubie-a7z/studio/console-integration
python3.13 prepare_console.py /path/to/studio-replica
python3.13 -I run_dev.py --check
python3.13 -I run_dev.py
```

`prepare_console.py` Refuse to overwrite existing output. When there is a workspace, keep the unexported modifications first; independent verification can be used `--output artifacts/rebuild/studio` Specify a directory that does not exist. Normal joint debugging and fixed use `workspace/studio`.

Browser opens <http://127.0.0.1:18880/>. This is the original Studio backend with simulated robotd/configd, and the port is fixed as `127.0.0.1:18701`, `18702`, `18880`. The emulator rejects device Unix sockets, real serial ports, external addresses, and real helpers; credentials, logs, and test status are only written to newly created `artifacts/dev-*`.`--check` Do not start the listening service. Ctrl+C will stop the two child processes without stopping the existing process or connecting to the main control.

## Verification

First perform contract and installer tests without using hardware:

```sh
python3.13 -m py_compile package_console.py prepare_console.py install_console.py run_dev.py
python3.13 -m unittest discover -s tests -p 'test_*.py'
node --test tests/startup-contracts.mjs
```

Regression related to the original Studio frontend running in the rebuilt workspace:

```sh
cd workspace/studio
node --test tests/models_ui_unit.mjs tests/ai_ui.test.mjs tests/ai_settings_lifecycle.test.mjs tests/updates_ui.test.mjs tests/wifi_find.mjs tests/stepper.test.mjs tests/motion_heartbeat.test.mjs tests/motion_studio_lifecycle.test.mjs
```

Installer tests use temporary directories and injected state guards to verify hash mismatches, path/link rejections, atomic replacements, failure recovery, and rollbacks; does not query the master. The first startup test verifies the real readback evidence, unloaded model, old servo cache, loss of connection and force removal confirmation, and cannot replace on-site action inspection. Tests involving mocked backends need to allow the native test port.

## Export and reproducible packaging

Modification only occurs in `workspace/studio/web/` When, export changes and build:

```sh
python3.13 package_console.py --export --release 20261109-console1
```

`--export` Compare `workspace/baseline-web.json` With the workspace, only change files are written to versionable `web/`, write to this directory at the same time `baseline-web.json`. It replaces the last exported sparse `web/`;The workspace will not be modified. Models, links, hidden files, unsupported types, or workspace backend summary changes can cause the export to fail. Explicit deletion of normal front-end files will be logged in `deleted-web.json`.

Later, in the new checkout directory, you can directly use the versioned front end and abstract to build, without relying on the workspace or adjacent upstream repository:

```sh
python3.13 package_console.py --release 20261109-console1
```

Output:

```text
artifacts/bundle/manifest.json
artifacts/bundle/payload/web/<Change file>
artifacts/console-web-20261109-console1.tar.gz
artifacts/console-web-20261109-console1.tar.gz.sha256
artifacts/install_console.py
artifacts/install_console.py.sha256
```

The manifest format and installer share the same verification code. new file `before_sha256` for `null`;Delete files `after_sha256` for `null` And no payload. The payload file set must be completely consistent with the manifest, and each SHA256 will be recalculated and checked. The package only contains `bundle/manifest.json` and `bundle/payload/web/*`, does not include installer, backend,`model/**`, `workspace/baseline-app.js`, `board-before`, key, log, or Python cache.

The same release and the same input generate the same compressed bytes under the same Python/zlib tool chain: files are sorted by path, tar time, owner, and permissions are fixed, and gzip time and file name fields are fixed. Compression algorithm toolchain changes may affect gzip bytes and should be reviewed using the Python/zlib version recorded at the time of release; manifests and file summaries are not affected by compression methods.

## Installation Preview, Apply and Rollback

The following commands are for subsequent installation or recovery. First transmit through existing authentication method `artifacts/` The compressed package, installer and respective `.sha256`;Do not log SSH passwords or private keys in the repository. The installer and payload are verified separately without entering the web directory. The board end uses the existing Studio independent Python to avoid system Python version differences.

```sh
cd /tmp
sha256sum -c console-web-20261109-console1.tar.gz.sha256
sha256sum -c install_console.py.sha256
mkdir console-web-20261109-console1
tar -xzf console-web-20261109-console1.tar.gz -C console-web-20261109-console1
/opt/microduck-studio/python/bin/python3 install_console.py /tmp/console-web-20261109-console1/bundle --base /opt/microduck-studio/app
```

The default command only verifies the package with the current frontend summary and lists the changes, output `preview: true`, `readiness_checked: false`, will not query or control the robot. If the summary does not match, you should first check the actual board version and bypass it without changing the manifest.

Before actual application, the maintenance control rights are returned on the page, and the on-site operator confirms the unloading force. The installer then performs an independent read-only check: the main control is in expected motion mode, policy is off, torque confirmation is off, and there are no maintenance/recovery/IMU verification tasks; at the same time, the running PID, binary, calibration file and the above three backend summaries are checked. Refuse to release when not satisfied, and do not send unloading or movement commands.

```sh
sudo /opt/microduck-studio/python/bin/python3 install_console.py /tmp/console-web-20261109-console1/bundle --base /opt/microduck-studio/app --apply
```

The installer backs up the complete web, and then publishes it with directory atomic swap; no restarting Studio or robotd, no changes to the main control binary, configuration or calibration. Only delete old files with the same name that have been changed `.gz`/`.br` Cache, model and its compressed files are retained. Check fingerprints and complete web before and after publishing. If failed, an atomic rollback will be attempted. Systems that do not support atomic directory exchange are rejected directly.

Successful JSON `backup` field points to `/opt/microduck-studio/console-backups/<Time and unique identification>/`, `rollback_command` Give accurate rollback parameters. The backup must keep the original path in `base.parent/console-backups/` and remain a private directory owned by the installer. After refreshing the page, check the desktop and mobile phone, login, real status, calibration entrance, model and settings, and then verify the actual functions by the on-site operator.

When rolling back, preview the `BACKUP` Replace with the real backup path of successful output:

```sh
/opt/microduck-studio/python/bin/python3 install_console.py --rollback BACKUP --base /opt/microduck-studio/app
sudo /opt/microduck-studio/python/bin/python3 install_console.py --rollback BACKUP --base /opt/microduck-studio/app --apply
```

Roll back to verify that the current complete front end is still the installed version and the backup summary has not changed, and then perform the same state guard and atomic swap; refuse to roll back when the front end has been modified to avoid overwriting subsequent work. No need to restart the service.

### Non-intervention release while the master is waiting on the bus

Default `--apply` Still requires motion/control, policy shutdown and full load shedding readback. If the on-site master only returns `mode: motion, phase: waiting_for_bus`, the torque and policy fields may not be read back, and cannot be called unloaded or the hardware is normal. explicit use `--static-startup` Static UI publishing is only allowed in this precise stage; this exception will not be made in other stages or modes.

```sh
sudo /opt/microduck-studio/python/bin/python3.13 /tmp/install_console.py /tmp/console-web-20261109-console1/bundle --base /opt/microduck-studio/app --apply --static-startup
```

This mode only exchanges the static web page directory, does not stop or start the service, does not issue motion, force, unload or repair commands, and does not refresh the open browser. Still refusing to maintain hold, active home recovery/IMU verification, explicitly enabled policy, complete verification of PID, binary, three backends, calibration and web fingerprinting. The phase must remain unchanged before and after publishing; cancel or restore the original web when it changes.

The result is clearly output `static_startup: true`, `readiness_checked: false`, `torque_off_verified: false`, do not describe a static release as having recovered from a device failure. The new page is loaded only after the user refreshes it actively; when the main control is waiting or the servo does not respond, it should be displayed truthfully and dealt with separately. Static rollback uses the same explicit parameter:

```sh
sudo /opt/microduck-studio/python/bin/python3.13 /tmp/install_console.py --rollback BACKUP --base /opt/microduck-studio/app --apply --static-startup
```

If the master has left `waiting_for_bus`, the command will be rejected; the read-only check status should be re-checked first, and then the corresponding normal process should be adopted.
