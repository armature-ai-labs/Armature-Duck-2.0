# 2026-11-04 Native supporting driver update and old transaction recovery

This version of the software package is bound to robotd `replica-imu-verify-control.48`(IPC API 43) Build with published padd mapping.
After updating the web software, you must still clearly confirm the installation of the native supporting driver on the software update page; changes in the web version do not prove that the driver has been updated.
This version of the new image has pre-installed fixed supporting drivers; only the complete disk components are reported to be installed if they are consistent with the actual running health check, and it does not claim to have old driver recovery backups.

Already `2026.10.31-r1` The card supporting the driver transaction operates in the following sequence:

1. Support the duck with your hands or a stand, turn off the policy and remove the force, turn off the voice, music and active sessions.
2. In the supporting driver area of the software update page, reconfirm and click **Restore the old supporting driver**. This step restores the original `.47`
   The complete old component and service configuration saved by the supporting driver transaction; retains its own parameters, calibration and handle persistent mapping configuration.
3. After confirming that the recovery is successful, confirm and install the supporting driver of this version. The updater first saves the original record of the old transaction and then creates a new transaction.
4. Only after the complete component vector and actual running process pass the verification, the page will report that this version of the supporting driver has been installed.

If the recovery explicitly initiated by this version of the updater in step 2 is interrupted, continue to support the unloading force, reconfirm on the same page and click **Resume unfinished companion driver updates**.
This version saves the original completed record before starting recovery; this version is allowed to continue recovery only if the fixed recovery starting point completely matches the original component record.
The same check is also used for explicit recovery after the target component is installed in this version to avoid losing the recovery entry when the interruption occurs between record submission and running baseline writing.

old `.47` When the transaction is completed, the new updater only allows the explicit recovery steps above and will not treat the old target as if this version is installed.
Nor will it directly overwrite the service configuration it owns. If old `.47` The transaction is still in progress, needs to be restored, needs to be cleaned up, or there are protection files left.
Must be used by the maintainer using the original `2026.10.31-r1` Updaters in signed software packages are restored first; keep records and protection files, and do not manually delete or start control services.

Robotd separate update has been completed or rolled back `.45`, `.46`, `.47` Transaction, only accepts explicitly registered predecessor SHA256 combinations.
After its final state identity is consistent with the current disk byte verification, the history can be saved and upgraded; unfinished transactions are still restored by the original signed version.
Unknown binaries, modified backups, user files or service configurations, incorrect IPC APIs, missing or tampered packages continue to be rejected.

This mechanism description and automated testing do not replace physical operation acceptance.
