# If the servo ID is not online, will it cause the hotspot not to appear?

> 2026-11-04 real machine feedback: A Zero 3W that uses the 20261027 image and the web software has been upgraded to 2026.10.3101. After moving to a place where the old Wi-Fi is unavailable, neither the mobile phone nor the computer can see the fallback hotspot. The system card does have network distribution services and hotspot configurations, and the historical kernel log has recorded AP startup; "pre-installed" alone cannot guarantee the success of this recovery. After reconnecting to the on-site Wi-Fi offline, the connection has been restored, and the IMU and 15 servos can be read back normally. The distribution network service logs at the time of the failure were not permanently saved, and the root cause could not yet be attributed to a certain code path.

Source code repair candidates target three reproducible gaps: the old network loop retry cannot be delayed indefinitely; the hotspot configuration on the disk is explicitly loaded first and the user password is retained; success is not reported when rebuilding, loading or activation status readback fails. The rollback determination is triggered after a total of 123 seconds of offline time, and device enumeration and command execution will take additional time. The 37 special tests of the candidates have been passed. The real machine disconnection fallback has not yet been deployed or verified, and the public image has not been updated.

When the old network is forgotten and the hotspot cannot be seen, priority is given to restoring it through the existing Bluetooth, SSH or serial port entrance; when none of them are available, the maintainer can add the known Wi-Fi configuration offline after confirming the disk identity and backing up the calibration. Do not format the system card, and do not use reflashing and recalibration as a required first step.

No. The current mirror is provided by `microduck-netcheck` Manage Wi-Fi and fallback hotspots. The service only relies on network management and first initialization sequence, not `robotd`, servo ID or bus IMU online. During the first initialization, create the hotspot configuration first, and then try to identify the I²C IMU; the hotspot configuration will be completed if the IMU is not found. The servo is not connected, the ID is not configured and the wireless hotspot should be checked separately.

## First confirm whether it is Zero 3W or Zero 3E

[Risa official description](https://docs.radxa.com/en/zero/zero3/getting-started/preparation): **The Zero 3W has onboard Wi-Fi, the Zero 3E does not have onboard Wi-Fi and uses an Ethernet port for networking.** If it is indeed 3E, the Wi-Fi hotspot cannot be issued without adding wireless hardware.

The current public replica image of this project is mainly adapted to Zero 3W, and the complete startup, network port and external wireless adaptation of Zero 3E have not yet been verified. Just because the processor is RK3566 does not mean that the kernel, device tree and network hardware can be directly used. 3E should first check whether the system is started and the network port is identified; when using an external wireless network card, you should also confirm that the driver and AP mode are supported. Current distribution network script usage `wlan0`, if the external network card appears as another interface name, it also needs to be adapted separately.

## When the system can log in, read this information first

Execute the following read-only command through an available network cable, SSH or serial terminal:

```sh
cat /proc/device-tree/model
nmcli -f DEVICE,TYPE,STATE,CONNECTION device
ip -br address
systemctl status microduck-firstboot microduck-netcheck NetworkManager --no-pager
journalctl -b -u microduck-firstboot -u microduck-netcheck -u NetworkManager --no-pager -n 80
```

- **3W No `wlan0`**: Check the board batch, wireless driver and device tree first; changing the servo ID will not cause the wireless network card to appear.
- **`wlan0` Connected to home Wi-Fi**: Use a device on the same network to access the current IP of the duck `8000` Port; not showing the fallback hotspot at the same time does not mean that the system is not connected to the Internet.
- **`wlan0` Exists but not connected**: View NetworkManager and `microduck-netcheck` Log confirming whether a saved network is being attempted, a hotspot is enabled, or a failure is reported. The first boot and connection attempt takes time and cannot be judged by the indicator light alone.
- **`Microduck-xxxx` Hotspot activated**: Access after the mobile phone connects to the hotspot `http://10.42.0.1:8000/`。%E7%9C%8B%E5%88%B0“%E6%97%A0%E4%BA%92%E8%81%94%E7%BD%91”%E6%8F%90%E7%A4%BA%E4%B9%9F%E5%8F%AF%E4%BB%A5%E4%BF%9D%E7%95%99%E8%BF%9E%E6%8E%A5，%E7%83%AD%E7%82%B9%E7%94%A8%E4%BA%8E%E6%9C%AC%E5%9C%B0%E6%8E%A7%E5%88%B6。
- **3E only has network port**: Check whether the network port has obtained an IP, and then access it from the same network; this project has not completed the board acceptance, and cannot directly promise that card replacement or software update can solve all adaptation problems.

Just keep the above device/service status when sharing logs, and do not disclose the Wi-Fi password, SSH private key or AI Key.

## A message to the group of friends

"The hotspot does not depend on the servo ID. First confirm whether you are using 3W or 3E: 3E does not have onboard Wi-Fi, and there will be no hotspot without a wireless network card; our current image is mainly adapted to 3W. After confirming the board type, check the network interface and startup log."
