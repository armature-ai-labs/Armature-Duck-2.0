# AI Assistant SSH connection guide

The user has confirmed the entrance, jump and step-by-step prompt scheme, and is required to implement and check the prompt and layout.

## Behavior and Layout

- A compact "Let AI connect duck (SSH)" entrance is provided after the overview dashboard and after the setting page title. Jump to `#/settings/ssh` And scroll to the connection guide; the settings navigation remains highlighted.
- Guidelines for reusing existing `/api/password`, `/api/ssh`, does not automatically open SSH, does not change authentication, system services or motion control.
- Display the web page password, SSH system password, and copy connection instructions in sequence. Web page password protects browser control; SSH password is used for computer terminal/AI assistant to log in to radxa system account. Save and modify independently. The confirmation input is only for verification. Enter it once for normal login.
- When the web page password has been set, the setting is displayed and the modification form is collapsed; when the SSH password is enabled or the public key is already available, the existing connection information is displayed, and there is no need to reset it. Public key management is placed in the expanded area and old functions are retained.
- If the SSH status fails, the service is not running, there is no web page login password, or the operation fails, it will be explained separately and a retry will be provided. The registration key or opening password will not be equated to a successful connection.
- The connection instructions include the verified motherboard address, account number, port 22, login command and password/public key method; copying is only provided when the system reports that SSH is running and there is a login method. Passwords are not generated, copied or stored. Selectable text is provided when the Clipboard API is not available in an HTTP environment.
- Desktop width follows the settings page, and all inputs and buttons in narrow screens are allowed to wrap; visible focus, form labels, and step status are retained.

## Validation boundaries

Use real Studio, an isolated fake robotd, and a helper fixture that only replaces the system SSH boundary. Browser verification entrance jump, difference between two types of passwords, password confirmation, saving the web page password and entering the next step, SSH opening/modification/failure/retry/enabled, public key compatibility, copying without password, manual method for HTTP copying failure, and 1440/390/320 pixel layout. Run existing authentication, SSH helper, keys and related backend regressions. The test does not connect to the physical duck, does not perform system SSH modifications, does not enable sports, and does not release upgrade packages.
