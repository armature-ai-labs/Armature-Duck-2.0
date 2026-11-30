# Studio Camera and ToF

The user proposed adding a new camera and ToF, and clearly confirmed that the two items were placed between the "handle" and "servo" on the left navigation as separate pages, providing images, readings, and connection status. Continue local development only and do not connect or update the board.

## Pages and Ranges

- Navigation is overview, handle, camera, ToF, servo, IMU, model, log, and settings. These two pages can also be accessed on mobile phones, and the touch portal remains available.
- The camera page connects to the existing mediad LAN WebRTC video signaling (default 8443). Does not embed older consoles with motion controls. The page can start/stop preview, reconnect, display connection/negotiation/playback/failure, actual video size and reception status. When entering automatic connection for the first time, leave or hide the page to turn off video and signaling, and reconnect after returning.
- The camera source distinguishes camera/test/unknown in the configuration from the producer simulated metadata of the running end; the configuration source cannot pretend to be verified real hardware. A clear prompt will appear when an existing image defaults to the test screen. Only requests media.video metadata, does not send motion, change settings, record or upload video.
- The ToF page provides an 8×8 distance heat map, effective grid number, nearest/farthest effective distance, sensor model and update time. You can view the millimeter value and original status of each grid; 5/9 and distance > 0 are valid, 255 is no target, and the rest are invalid; no target/error is not drawn as a 0mm obstacle.
- ToF uses the tof.stream read-only interface of the existing tofd to fetch the latest frames on demand; background/leaving stops polling and does not continue to occupy the serial port or motion RPC. The geometry is fixed at 8×8, and the array, value, message size and read timeout are strictly verified; missing sensors, service not online, waiting for the first frame, bad data and disconnection are explained respectively.
- This round does not add obstacle avoidance/navigation, does not change the servo or motion protection, does not start/restart system services, and does not modify the mirror configuration. If the service is not available, it must be displayed as it is, and demo data cannot be used to pretend to be hardware.

## Boundaries and Architecture

Studio adds sensors.py, which provides configuration read-only summary CameraInfo and on-demand ToF snapshot. HTTP endpoints GET /api/camera and GET /api/tof both use the existing login/Host verification and no-store. ToF reading uses independent connections, total timeout and concurrent merging, without blocking emergency stops. ToF JSON has an upper limit of 64KiB and does not accept any client address. The CLI provides controlled development/installation address configuration and does not accept sockets or URLs on web pages.

CameraInfo: `{source:'camera'|'test'|'unknown', source_label, source_basis:'config', source_verified:false, signaling_port:8443, error:null}`. By default, HTTP success only means that the configuration has been read; the actual video status is confirmed by the browser and mediad handshake and video playback. When the configuration cannot be found, signaling can still be attempted, and the missing configuration is not regarded as a missing camera.

ToFView: `{state:'ready'|'unavailable'|'waiting'|'error', connected, sensor, reason, rows:8,cols:8,hz, seq, age_ms, distance_mm:[64],status:[64],valid_count,nearest_mm,farthest_mm, zones:[{kind:'range'|'no_target'|'unusable',mm,status}], simulated:false}`. When the running sensor is sim/fake, simulated must be true. When there is no valid frame, the array is empty/statistics are empty, and the old value cannot be displayed as the current value. tofd does not support hello, and tof.stream is requested directly after connection.

WebRTC client is independent of camera-link.js, reusing the existing GStreamer welcome/list/startSession/sessionStarted/peer/endSession protocol. Strictly corresponds to sessionId, serial processing SDP/ICE, RTCDataChannel only sends media.video read requests; does not import the control part of the old console. Media/signaling all have failure status, stop release, hidden release and timeout; candidate/negotiation messages have size limits. Fails explicitly when there is no recognized native producer.

## Verification

Write failed use cases first and then implement them: ToF valid/no target/invalid/negative distance, array error, first frame timeout, disconnection, read merging and socket release; camera source configuration, read-only HTTP session protection; WebRTC signaling sequence and video status real readback, error/stop release/reconnect; browser two-page navigation, 8×8 image, empty/error state, leave/background stop request, mobile phone layout. Testing can use clearly labeled fake sensors and video streams. Acceptance of the real machine will be done after the user confirms the connection.
