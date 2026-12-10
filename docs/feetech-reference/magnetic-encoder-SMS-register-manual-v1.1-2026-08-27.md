# Magnetic encoding SMS servo-memory table analysis

# 1 Servo communication protocol
The servo uses the FT-SCS custom protocol, and the factory default serial port configuration. The default baud rate of the SMS servo is 115200 and uses RS485 bus communication; the baud rate can be configured in the range of 38400~1Mbps, and the default communication address (station number) is 1.
[FT-SCS custom protocol](http://doc.feetech.cn/#/tiaozhunlujingft?srcType=FT-SCS-Protocol-41ad23fe8a244712ba160b93)

# 2 Servo memory table definition
If the function address uses two bytes of data, the low-order byte is at the front address and the high-order byte is at the back address.
## 2.1 version information
|AddressDEC|Address HEX|Function name|number of bytes|initial value|Permissions|Value range|Unit|Description|
|-|-|-|-|-|-|-|-|-|
|0|0x00|Firmware major version number|1|--|Read only||||
|1|0x01|Firmware minor version number|1|--|Read only|||
|2|0x02|END|1|0|Read only|||0 indicates little-endian storage structure|
|3|0x03|Servo main version number|1|--|Read only||||
|4|0x04|Servo minor version number|1|--|Read only||||

## 2.2 EPROM configuration
AddressDEC|Address HEX|Function name|number of bytes|initial value|Permissions|Value range|Unit|Description|
|-|-|-|-|-|-|-|-|-|
|5|0x05|Servo ID|1|1|Read and write|0 ~ 253|No.|Unique master ID on the bus|
|6|0x06|baud rate|1|0|Read and write|0 ~ 7|None|0-7 respectively represent the baud rate: 1000000(0), 500000(1), 250000(2), 128000(3), 115200(4), 76800(5), 57600(6), 38400(7)|
|7|0x07|Response return delay|1|0|Read and write|0/50 ~ 253|2us|The maximum settable return delay is 254*2=508us, 0 means the minimum return delay, set <50 and the default is still 50 (100us)|
|8|0x08|Response status level|1|1|Read and write|0 ~ 1|None|0: Except for read instructions and PING instructions, other instructions do not return response packets; 1: Return response packets for all instructions.|
|9|0x09|Minimum angle limit|2|0|Read and write|0 ~ 4094|0.087 degrees|This value is 0 during multi-turn absolute position control|
|11|0x0B|Maximum angle limit|2|4095|Read and write|1 ~ 4095|0.087 degrees|This value is 0 during multi-turn absolute position control|
|13|0x0D|Maximum temperature limit|1|70|Read and write|0 ~ 100|°C||
|14|0x0E|Maximum input voltage|1|--|Read and write|0 ~ 254|0.1V||
|15|0x0F|Minimum input voltage|1|40|Read and write|0 ~ 254|0.1V||
|16|0x10|Maximum torque|2|1000|Read and write|0 ~ 1000|0.1%|Assign value to address No. 48 torque limit after power on|
|18|0x12|Phase|1|--|Read and write|0 ~ 254|None|Special function byte, cannot be modified without special requirements|
|19|0x13|Uninstall conditions|1|--|Read and write|0 ~ 254|None|Setting the corresponding bit to 1 means turning on the corresponding protection, and setting the corresponding bit to 0 means turning off the corresponding protection.|
|20|0x14|LED alarm condition|1|--|Read and write|0 ~ 254|None|Setting the corresponding bit to 1 turns on the flashing light alarm, and setting the corresponding bit to 0 turns off the flashing light alarm.|
|21|0x15|Position loop P proportional coefficient|1|--|Read and write|0 ~ 254|None|Proportional coefficient of control motor (1/4)|
|22|0x16|Position loop D differential coefficient|1|--|Read and write|0 ~ 254|None|Differential coefficient of control motor (1/8)|
|23|0x17|Position loop I integral coefficient|1|0|Read and write|0 ~ 254|None|Integral coefficient for controlling the motor|
|24|0x18|Minimum starting torque|1|--|Read and write|0 ~ 254|0.1%|Set the minimum output starting torque of the servo|
|25|0x19|Points limit value|1|0|Read and write|0 ~ 254|None|Maximum integral value = integral limit value*4, 0 means turning off the integral limit function, position mode 0 and mode 4 are in effect|
|26|0x1A|Forward insensitive area|1|1|Read and write|0 ~ 16|0.087 degrees|The smallest unit is a minimum resolution angle|
|27|0x1B|Negative insensitive area|1|1|Read and write|0 ~ 16|0.087 degrees|The smallest unit is a minimum resolution angle|
|28|0x1C|Protection current|2|511|Read and write|0 ~ 2047|6.5mA|The maximum settable current is 500 * 6.5mA = 3250mA|
|30|0x1E|Angular resolution|1|1|Read and write|1 ~ 128|None|Amplification factor for the sensor’s minimum resolution angle|
|31|0x1F|Position offset|2|0|Read and write|0 ~ 8191|0.087 degrees|0 ~ 2047 represents 0 ~ 2047; 2048 ~ 4095 represents 0 ~ -2047; 4096 ~ 6143 represents 2048 ~ 4095; 6144 ~ 8191 represents -2048 ~ -4095 (represents the offset position -4095 ~ 4095)|
|33|0x21|Operation mode|1|0|Read and write|0 ~ 2|None|0: Position servo mode; 1: Motor constant speed mode; 2: PWM open-loop speed adjustment mode; 3: Step mode|
|34|0x22|Maintain torque|1|20|Read and write|0 ~ 254|1%|Output torque after entering overload protection. For example, setting 20 means 20% of the maximum torque.|
|35|0x23|Protection time|1|200|Read and write|0 ~ 254|10ms|The current load output exceeds the overload torque and maintains the timing duration. For example, setting 200 means 2 seconds, and the maximum setting is 2.5 seconds.|
|36|0x24|Overload torque|1|80|Read and write|0 ~ 254|1%|The maximum torque threshold to start the overload protection timer. For example, if 80 is set, it means 80% of the maximum torque.|
|37|0x25|Speed closed loop P proportional coefficient|1|--|Read and write|0 ~ 254|None|In motor constant speed mode (mode 1), speed loop proportional coefficient|
|38|0x26|Overcurrent protection time|1|200|Read and write|0 ~ 254|10ms|Maximum settable is 254 * 10ms = 2540ms|
|39|0x27|Speed closed loop I integral coefficient|1|--|Read and write|0 ~ 254|None|In motor constant speed mode (mode 1), speed loop integral coefficient|

## 2.3 SRAM control
AddressDEC|Address HEX|Function name|number of bytes|initial value|Permissions|Value range|Unit|Description|
|-|-|-|-|-|-|-|-|-|
|40|0x28|Torque switch|1|0|Read and write|0 ~ 2|None|Write 0: turn off the torque output; write 1: turn on the torque output; write 128: any current position is corrected to 2048|
|41|0x29|Acceleration|1|0|Read and write|0 ~ 254|8.7 degrees/second^2^|Servo running acceleration/deceleration, 0 means maximum acceleration|
|42|0x2A|target position|2|0|Read and write|-32767 ~ 32767|0.087 degrees|Absolute position control mode, the maximum corresponds to the maximum effective angle, BIT15 is the direction bit|
|44|0x2C|PWM open loop speed|2|1000|Read and write|0~1000|0.1%|Valid in PWM open-loop speed adjustment mode, BIT10 is the direction bit|
|46|0x2E|Running speed|2|Servo factory default maximum speed|Read and write|-32767 ~ 32767|0.732RPM/0.0146RPM|Control the maximum operating speed of the motor, BIT15 is the direction bit; speed 0 defaults to the maximum speed, and can be set by phase to 0 to indicate stop; the speed unit can be set by phase, with two units of 0.732RPM/0.0146RPM. The speed unit is set to 0.0146RPM, and its accuracy is also 0.732RPM.|
|48|0x30|Torque limit|2|Maximum torque (16), default 1000|Read and write|0 ~ 1000|0.1%|The user can modify this value programmatically to control the output of stall torque.|
|50~54|0x32~0x36|No definition|1||||||
|55|0x37|Lock symbol|1|1|Read and write|0 ~ 1|None|Write 0 to close the write lock, and the value written to the EPROM address will be saved when the power is turned off; write 1 to open the write lock, and the value written to the EPROM address will not be saved when the power is turned off.|

## 2.4 SRAM feedback
|AddressDEC|Address HEX|Function name|number of bytes|initial value|Permissions|Value range|Unit|Description|
|-|-|-|-|-|-|-|-|-|
|56|0x38|Current location|2|--|Read only|--|0.087 degrees|Feedback the current absolute position of the servo, BIT15 is the direction bit; step mode 3 returns the step difference between the current position and the target position, BIT15 is the direction bit|
|58|0x3A|Current speed|2|--|Read only|--|0.732RPM/0.0146RPM|Feedback the current rotation speed of the motor. The speed unit is set according to the phase. BIT15 is the direction bit.|
|60|0x3C|Current load|2|--|Read only|--|0.1%|The voltage duty cycle of the current control output drive motor, BIT10 is the direction bit|
|62|0x3E|Current voltage|1|--|Read only|--|0.1V|Current servo operating voltage|
|63|0x3F|Current temperature|1|--|Read only|--|°C|Current internal operating temperature of the servo|
|64|0x40|Asynchronous write flag|1|0|Read only|--|None|When using asynchronous write instructions, the flag bit|
|65|0x41|Servo status|1|0|Read only|--|None|The corresponding bit is set to 1 to indicate that the corresponding error has occurred.|
|66|0x42|Moving logo|1|0|Read only|--|None|The flag is 1 when the servo is moving, and is 0 when the servo reaches the target and stops; the target position remains 0 when the servo does not update.|
|67|0x43|target position|2|0|Read only|--|0.087 degrees|Current target position|
|69|0x45|Current current|2|--|Read only|--|6.5mA|Feedback current motor phase current|
|71|0x47|No definition|2|--|Read only|--|--||

## 3.5 Factory parameters
|AddressDEC|Address HEX|Function name|number of bytes|initial value|Permissions|Value range|Unit|Description|
|-|-|-|-|-|-|-|-|-|
|80|0x50|Movement speed threshold|1|--|Read only|--|--|--|
|81|0x51|DTs(ms)|1|--|Read only|--|--|--|
|82|0x52|Speed unit coefficient|1|--|Read only|--|--|--|
|83|0x53|Hts(ns)|1|--|Read only|--|--|20.83ns, valid for SMS servo firmware >=2.54, keep 0 for other versions|
|84|0x54|Maximum speed limit|1|--|Read only|--|--|Unit 0.732rpm|
|85|0x55|Acceleration limit|1|--|Read only|--|--|--|
|86|0x56|Acceleration multiple|1|--|Read only|--|--|When the acceleration is 0, the acceleration multiplier takes effect. The acceleration multiplier and acceleration are both 0 at the same time, which means the servo responds the fastest.|

# 3 special byte explanation
## 3.1 Servo phase
- **Number of bits/bit weight: Description**
- BIT0 (1): driving direction phase; (0) forward, (1) reverse
- BIT1 (2): Transaxle mode; (0) brushless, (1) brushed, restart to take effect
- BIT2 (4): Speed unit; (0)0.732RPM, (1)0.0146RPM
- BIT3 (8): Speed mode; (0) speed 0 means stop, (1) speed 0 means maximum speed
- BIT4 (16): Angle feedback mode; (0) feedback single-turn angle, (1) feedback full angle
- BIT5 (32): voltage sampling, (0) 1.5K low voltage sampling, (1) 1K high voltage sampling
- BIT6 (64): PWM frequency, (0)24kHz, (1)16kHz
- BIT7 (128): Position feedback direction phase, (0) forward, (1) reverse
- <div style="padding: 8px 16px;background-color: #fff9e9;border-radius: 4px;border-left: 5px solid #fbc302;margin: 20px 0;">If multiple bits are set at the same time, the phase value of the servo is the sum of the individual bit values. For example: if the original phase value is 0 and the servo runs in the reverse direction, the phase value is 128+1=129;
</div>

## 3.2 Servo status
**Servo status: 0 means normal, 1 means abnormal**
- **Number of bits/bit weight: Description**
- BIT0(1): voltage status
- BIT1(2): Magnetic encoding status
- BIT2(4): Temperature status
- BIT3(8): Current status
- BIT4(16): ----
- BIT5(32): Load status
- BIT6(64): ----
- BIT7(128): ----
- <div style="padding: 8px 16px;background-color: #fff9e9;border-radius: 4px;border-left: 5px solid #fbc302;margin: 20px 0;">If there are multiple states at the same time, the status value of the servo is the sum of each bit value. For example: voltage overvoltage/undervoltage and servo overheating, then the servo status value is 4+1=5;
</div>

## 3.3 Uninstall conditions
**Uninstall condition: 0 means closed, 1 means open**
- **Number of bits/bit weight: Description**
- BIT0(1): Voltage protection
- BIT1(2): Magnetic coding protection
- BIT2(4): overheating protection
- BIT3(8): Overcurrent protection
- BIT4(16): ----
- BIT5(32): Load overload
- BIT6(64): ----
- BIT7(128): ----
- <div style="padding: 8px 16px;background-color: #fff9e9;border-radius: 4px;border-left: 5px solid #fbc302;margin: 20px 0;">If multiple bits are set at the same time, the unloading condition value of the servo is the sum of the values of each bit. For example: if voltage protection and overheating protection are turned on at the same time, the unloading condition value is 4+1=5;
</div>

## 3.4 LED alarm conditions
**LED alarm condition: 0 means off, 1 means on**
- **Number of bits/bit weight: Description**
- BIT0(1): Voltage alarm
- BIT1(2): Magnetic coding alarm
- BIT2(4): Overheating alarm
- BIT3(8): Overcurrent alarm
- BIT4(16): ----
- BIT5 (32): Load overload alarm
- BIT6(64): ----
- BIT7(128): ----

- <div style="padding: 8px 16px;background-color: #fff9e9;border-radius: 4px;border-left: 5px solid #fbc302;margin: 20px 0;">If multiple bits are set at the same time, the LED alarm condition value of the servo is the sum of the values of each bit. For example: if the voltage alarm and overheat alarm are turned on at the same time, the alarm condition value is 4+1=5;
</div>
