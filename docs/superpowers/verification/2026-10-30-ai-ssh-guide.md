# AI Assistant SSH connection guide verification

Date: 2026-10-30 (Asia/Tokyo). Workspace:`feat/ai-ssh-guide-20261030`, based on `bfeb2e0`; Only implement local software, do not publish or install it to the physical motherboard.

## Result

- Add real Edge end-to-end test first red: the old page does not `.overview .ai-ssh-entry`, failed as expected; evidence is outside the workspace `artifacts/ai-ssh-guide-20261030/red/`.
- After the implementation is completed, the new browser test is passed. Final evidence:`artifacts/ai-ssh-guide-20261030/final/browser.json` and `shots/`, the page exception list is empty.
- Verified: Entrance and setting sub-routing, positioning and navigation are highlighted; new cookie/CSRF can continue to set SSH after the first normal (non-dev-autologin) web page password is saved; mismatched confirmation password does not take effect; password input is cleared after saving; existing web page password, existing SSH and public key login do not need to be reset; reproducible connections will not be displayed when the unknown state and the service are not running; if the operation fails, you can try again; public key registration and only public key login are retained; the connection text does not contain a password; you can manually select the text after the clipboard is rejected; the PowerShell public key path retains the backslash.
- Check the 1440, 390, and 320 pixel widths one by one to see if there is no horizontal overflow, and visually check the initial settings of the desktop, the configured status of the mobile phone, and the connection information in step 3/copy the fallback screenshot.
- Command record for fake robotd does not appear `robot.init/enable/do/head/mouth/move`. The fixture only simulates system SSH status/password calls, and the public key directory is a dedicated temporary directory; the local system account, SSH service, and personal key are not modified.

## Execution command and scope

in `software/studio` Under Python 3.13, use repository vendored deps:

```powershell
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.','dev'];import unittest;unittest.main(module=None,argv=['tests','-v','tests.test_ssh_guide_e2e'])"
```

Final 1 pass, 4.900 seconds;`SSH_GUIDE_E2E_DIR` points to the above `final` Directory. Independent read-only reviewers also run and pass the same browser test.

```powershell
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.','dev'];import unittest;unittest.main(module=None,argv=['tests','-v','tests.test_auth_log','tests.test_sshkeys','tests.test_helper_ssh','tests.test_http'])"
```

144 entries, 117.274 seconds, exit code 0, 2 Linux permission/symbolic link checks skipped on Windows. Output retains unclosed files/sockets from old tests ResourceWarning and Windows None `socket.AF_UNIX` Exception in audio background thread; not zero warning statement. No modifications were made to the audio or these existing tests, nor are the full Studio test suite claims passed.

The old SSH card browser is back:

```powershell
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.','dev'];import unittest;unittest.main(module=None,argv=['tests','-v','tests.test_commit_e2e.CommitE2E.test_01d_ssh_card_on_the_more_page'])"
node --check web/settings-access.js
node --check web/app.js
node --check tests/ssh_guide_e2e.mjs
git diff --check
```

Old browser use case 1 pass, 3.216 seconds; original assertion does not need to be modified. JS syntax and whitespace checks pass.

## Review and delivery restrictions

The independent read-only code review was completed, and no Critical/Important/Minor issues were found. The authentication session connection, old public key operation, password not entering the connection description, copy fallback, unknown status, routing and layout were reviewed.

The existing 2026.10.30 software packages and images remain in their original release status; there are no new version numbers, signed packages, GitHub pushes or physical duck deployments this time. Real board SSH end-to-end acceptance has not yet been performed.
