# Cubie A7Z duck machine image

This image is for **Radxa Cubie A7Z + HD1910 servo/bus IMU assembly for current project**, deliver the system, network distribution network, Studio, A7Z main control program and action model together. Candidate files are:

```text
artifacts/cubie-a7z-duck-20261109-preview1.img.xz
artifacts/cubie-a7z-duck-20261109-preview1.img.xz.sha256
artifacts/cubie-a7z-duck-20261109-preview1.img.xz.manifest.json
```

See attachment for image download and verification [A7Z preview1 Release](https://github.com/Liangjin5437/microduck-replica/releases/tag/a7z-duck-image-20261109-preview1), the source code is maintained at [Liangjin5437/microduck-replica](https://github.com/Liangjin5437/microduck-replica) of `radxa-cubie-a7z/`. The complete image is distributed as a Release attachment and does not include Git source code.

Published preview1 is the historical preview image built before the fix. The read-only installer, image directory permissions and Wi-Fi network fixes in the current source code still need to be repackaged and verified on the actual machine. Original board during build `BOARD_IP` The connection has timed out, and the historical image burning startup, physical IoT, actions and sounds are still to be accepted.

## Burning and first use

1. Check the same name `.sha256`, with support `.img.xz` The burning tool writes to a microSD card of at least 8 GB (6,776,878,080 bytes after decompression). Writing will clear the target card's data.**Do not use Zero 3W image instead.**
2. Put the card into A7Z, connect the corresponding hardware and power it. The first startup will complete system initialization, partition expansion, device identity and sound file generation; wait for the distribution network hotspot to appear.
3. Mobile phone connects to passwordless hotspot `qiqilong_XXXX`, stay connected when prompted "No Internet". open [http://10.42.0.1/](http://10.42.0.1/), fill in the user's own Wi-Fi name and password. After submission, the hotspot is temporarily closed; if the connection fails, the hotspot will be restored and the reason will be displayed on the page.
4. The phone returns to the same Wi-Fi, turn on `http://cubie-XXXX.local:8000/`。%E8%8B%A5%E6%89%8B%E6%9C%BA%E4%B8%8D%E6%94%AF%E6%8C%81 `.local` Analysis, find the duck’s address from the router, open `http://%E8%AE%BE%E5%A4%87IP:8000/`。%E9%85%8D%E7%BD%91%E9%A1%B5%E4%BD%BF%E7%94%A8 **80** Port, used by Studio **8000** port.
5. Enter Studio and complete the servo zero position/direction, IMU installation direction and main program calibration submission in sequence. The new assembly must be recalibrated; the mirror image does not inherit the motion authorization of the other duck. The initial Studio can be opened directly on the same network, and the management password can be established in the settings. The system retains the default login credentials for the base release and changes them after the first login. `radxa` User password.
6. After the calibration is passed and the page is confirmed to be ready, the on-site operator supports and checks the range of activities, and then explicitly performs standing up, walking and other actions. Mirror startup will not automatically stand up or move around.

The device's machine-id, hotspot/hostname suffix, and SSH host key are generated when the new device starts. Do not copy the original board's Wi-Fi password, Studio login status, or SSH host key to others. After the Wi-Fi is saved, it will try to reconnect when it is turned on later; when there is no available network, the network hotspot will be restored.

## Packaged functionality

- Studio debugging, servo and IMU calibration, web virtual controller and current central control front end `20261109-console1`.
- Walking/holding, sitting/standing up, lowering your head to pick up, rolling forward, left and right kicking models; the included pulley model resources are also retained.
- The duck call synthesis program and the first sound library are generated, and the main control plays the sound through ALSA. Configure using `default` The actual speaker/amplifier output of the sound card and A7Z still needs to be confirmed on the board; the packaged sound program cannot prove that duck calls can be heard.
- Automatic network configuration, A7Z UART adaptation and existing temperature control policy.

First start **commissioning calibration mode**, 15 joints and the IMU are not authorized to move; Studio switches to normal mode after submitting the new calibration, and then the action is started by humans. In calibration mode, the main control audio is turned off. Normal duck calls should be checked after completing the calibration.

Physical controllers, configd configuration in Studio, camera, ToF, continuous speech recognition, and joint tracking backends are not enabled in this version. Use an independent web page when connecting to the Internet for the first time; the web virtual controller does not rely on the physical controller service. Previous installations had physical feedback, and there were also unresolved records of occasional bus read failures; this root cause was not fixed in this package. Sustained gait, picking and rolling remain to be verified in the field.

## Maintainer rebuild

The build requires the fixed external inputs listed below; ordinary source code checkout does not contain complete dependencies and cannot be rebuilt directly with one click. The script retains the default value of the original build directory layout, and the maintainer must prepare input that matches the version, summary, and directory location, or explicitly configure the input parameters of the corresponding script;`create_image.py` The entrance is currently only available `--base`, `--output`, `--release`.

Execute in this directory; use a new output path, the build program refuses to overwrite existing products:

```sh
python3 create_image.py \
  --base ../os/radxa-a733_bullseye_kde_r6.output_512.img.xz \
  --output artifacts/cubie-a7z-duck-local-rebuild.img.xz \
  --release a7z-duck-local-rebuild
```

Requires Python 3.13 (3.13.6 used this time),`xz`, `debugfs` and `e2fsck`;Keep enough temporary disk space to accommodate the decompressed image, root partition copy, and compressed output. The build is done on a local copy of the file, without connecting the board or writing to the physical disk.

The source files and versions are fixed as follows:

- Basic system:`../os/radxa-a733_bullseye_kde_r6.output_512.img.xz`.
- Action, Sound and Inference Library: External Runtime Archive `Microduck-Robotd-FT6-R17.tar.gz`(The default layout of the script is adjacent `10fanhao_duck/runtime/microduck-hd1910/firmware/console/updates/`); SHA256 is `bcfd5c183c697b9c4e0fdbd563d995eda6a48331a7c49b9e76d20bd156c65cce`. Check the archive file by file `SHA256SUMS`.
- A7Z robotd: `../control/artifacts/robotd`; SHA256 is `1e46542006209b10a1e1d4d07bceb66bd492e6057138b7a4491dce47d9f940dc`, see the build record `../control/runtime-build.json`.
- Studio standalone Python and dependencies:`../studio/artifacts/cubie-studio.tar.gz`; SHA256 is `db8bcde8d9823c3e10abce1a015cd2422b81c25b279ac4f6a516d51c1fd10590`. The latest application is provided by the external Studio source code repository (the default layout of the script is adjacent `10fanhao_duck/studio-replica`Fixed commit in ) `f682b7bd30d1ef4e6f931db16406b340d4d54fec`, A7Z patch in this repository and `../studio/console-integration/web/` Reconstruction, separate verification summary of three key backend files.

`prepare_runtime.py` Generate new assembly configuration and runtime overlay;`prepare_image.py` Add the latest Studio, first startup, network configuration and service configuration;`build_image.py` Apply the overlay to the original system root partition. Old R17 `service.sh` The general upgrade process is not suitable as the A7Z upgrade entry for this image. Distribute with package license, model source, and third-party notices preserved.

## Historical preview1 verification record

This machine has passed 99 related tests: 17 imaging tools, 12 distribution networks, 9 temperature controls, 43 front-end installers, and 18 first-time startup contracts. In addition, all action model paths, inference library dependencies, and Studio calibration build/verification processes have been statically checked;`units_verified=false` Does not prevent normal calibration submission, it indicates that the current conversion has not been confirmed.

This image has been generated: 1,191,047,044 bytes after compression, 6,776,878,080 bytes after decompression, SHA256 is `5ff1112d37f843f6da3335a0e1f56f741945acd639515a3b840967c2146a9e25`. The content, permissions and owners of 5,364 items covering files/directories/links were read back and passed the primary and secondary GPT verification.`e2fsck -fn` Exit 0,`xz -t` Passed; see namesake for full list `.manifest.json`. This record does not replace the actual startup and action acceptance after programming.

When troubleshooting the first startup, you can view:

```sh
systemctl status cubie-duck-firstboot robotd microduck-studio cubie-provision --no-pager
journalctl -u cubie-duck-firstboot -b --no-pager
cat /var/lib/cubie-duck/firstboot.done
cat /var/lib/cubie-duck/audio-devices.txt
```

The publishing information in the image is located at `/usr/share/cubie-duck/image-release.json`;Runtime summary at `/usr/share/cubie-duck/runtime-manifest.json`. When the initial calibration is not completed or the servo/IMU is missing, you should first deal with the problems reported on the page and then verify the action.
