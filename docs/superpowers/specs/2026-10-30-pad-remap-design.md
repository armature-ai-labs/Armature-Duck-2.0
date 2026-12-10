# Handle remapping/calibration

The user has confirmed the simulator-style button learning plan and requires complete implementation: click on the web page target button, and then press the physical handle button; double joystick/trigger calibration, test and save, reconnect and load. Together with the previous AI SSH guidance, it will be retained in the local software branch and physical motherboards will not be released or deployed at this time.

## Interface and Responsibilities

Add "Remap/Calibrate" next to the controller title to open an independent learning panel. Key targets include south/east/west/north (standard positions of A/B/X/Y), LB/RB, Select/Start, four directions, L3/R3, optional Home; supports item-by-item selection, re-recording, skipping optional items, cancel, and restore to default. The four joystick axes and LT/RT can be selected as axis source or digital trigger source; start the joystick in the specified positive direction, push both ends and return to the center to confirm, press the trigger to the end and release it to confirm. Test in real time before saving and still disable motion output. The relationship between the standard key positions on the diagram and the user's physical printing must be made clear.

Normal mapping is performed by the same raw input binding in padd and read back to the web page. The default device follows the existing path of gilrs; the custom device is saved according to the kernel bus type, manufacturer/product and capability combination identification, and the Bluetooth/USB mode is separated. When the old driver does not have new capabilities, it will clearly prompt you to upgrade the supporting padd, and it will not allow fake saving of web pages or just change the icon.

## Driver Boundary and Wire Protocol v1

Reserved `/run/padd/pad.sock` Read-only raw input stream. New `/run/padd/mapping.sock`, all of padd, robot group 0660; only accepts one line of JSON of limited length and returns one line of JSON, timeout/concurrency is bounded. new interface itself `version:1`, do not fabricate legacy support. Default persistence directory `/var/lib/padd`, systemd `StateDirectory=padd`, save the atom to `mappings.json`; New command line parameter allows isolation of test directories.

Request format `{op, ...}`;response `{ok:true,version:1,status:{...},token?:string}` or `{ok:false,version:1,error:string,code:string}`.

- `status`: Read only.
- `begin {device_id}`: The main program must be able to prove that the policy has been stopped and is not in a transitional state; the main loop will return the unpredictable session token after confirming the pause output.
- `renew {token}`: Session lease period 5 seconds. The page renews every second; it does not renew indefinitely in the background.
- `preview {token,bindings}`: Verify and save the memory draft, read back preview status, do not write to disk/resume motion.
- `save {token,name,bindings}`: Verify the complete configuration and save it atomically, switch to the state of waiting for retrieval, clear the old key edges, and save only if the retrieval is successful.
- `cancel {token}`: Discard the draft, keep the old configuration, and wait for all keys to be released/the joystick to return to center.
- `reset {token}`: Delete the current device custom configuration, return to the default mapping, and wait for the return.

`status` Exact field:

```
device: null | {id,name,node,unique?,bus,vendor,product,axes:[{code,name,min,max,flat,fuzz,value}],buttons:[{code,name,pressed}]}
raw: {seq:u64,buttons:{decimal_code:bool},axes:{decimal_code:i32},events:[{seq:u64,kind:u16,code:u16,value:i32}]} | null
mapped: {buttons:{role:bool},axes:{lx,ly,rx,ry,lt,rt}} | null
preview: with mapped Same shape or null
profile: null | {schema:1,name,bindings:{role:binding}}
session: null | {phase:"learning"|"waiting_neutral",remaining_ms:u64}
output_blocked: bool
```

Session token is only returned in begin and is not exposed in normal status. raw.events is a bounded recent event history, each monotonic seq, the client presses the cursor to learn, and the keys that have been pressed before entering the learning cannot be mistaken. Device changes/drops and SYN_DROPPED invalidate the capture and pause it, waiting for a fresh reread and retrieval.

Binding shape:

```
key: {kind:"key",code:u16}
axis_button: {kind:"axis_button",code:u16,value:-1|1}  # Digital Cross Cap
axis: {kind:"axis",code:u16,min:i32,max:i32,center:i32,invert:bool,deadzone:f64}
```

buttons use key or digital cross cap; LT/RT can use key or axis; lx/ly/rx/ry must use axis. The coordinates are uniformly positive to the right/down, trigger 0..1; the difference between the Y-axis of padd and gilrs is only at the boundary transformation. The range and source code capabilities are strictly verified, and the same button, cross cap in the same direction, and the same axis cannot be bound repeatedly (the positive and negative cross caps can be used separately). Save must have Select, Start, lx/ly/rx/ry; others can be skipped and will not trigger actions if not set. The number of data, files, roles, and devices are all bounded.

## Security and Sessions

Learning only reads raw data and does not send actions. Clear the continuous speed, attitude latch and mouth target at one time during pause, disable skills, mode switching, long press to shut down, and R3 voice; retain the web page unloading force. Pause does not disguise the loss of the handle and automatically sits down without triggering the loss. After termination, timeout, disconnection, or device replacement, the neutral input must be stabilized before recovery; old edges and long press timing cannot traverse the session.

Studio connects to conn by page and holds the token exclusively; other tabs can view the status, but this session cannot be modified. Cancel or stop renewal when closing, background, or navigating away. Reject web action sessions, motion, calibration/server sessions and updates before starting, and reject other web action entries during learning. The original motherboard program still needs to perform pause/return gate control independently and cannot be blocked by the web page alone.

## Verification

Rust Synthetic Raw Frame Verification AB Swap, Stick Reaxis/Reverse/Center/Dead Zone, Digital vs. Analog Triggers, Cap Axis, Save Reread, Identity Mode Isolation, Exception Files, and Lease/Edge Gating. Python unit verifies learning, normalized contracts and session ownership, and uses isolation fixtures for serial ports/inputs. Real browser uses isomorphic driver fixture to verify from click key learning to save readback, reconnection, restore default and mobile layout; confirm that there are no robot motion requests. Linux verifies actual padd control loop, ARM64 builds padd. There are separate lines for acceptance of real handles of different models, not pretending that software simulation has replaced the real thing.
