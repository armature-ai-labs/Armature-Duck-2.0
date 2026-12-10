# Servo SCS communication protocol

# 1 Communication Protocol Summary
The communication level adopts the TTL level method that is compatible with high-speed communication and the RS485 method with strong anti-interference ability. The communication still uses asynchronous duplex, and the sending and receiving signals are processed asynchronously.
The communication between the controller and the servo adopts question and answer mode. The controller sends out a command frame and the servo returns a response frame.
A bus control network allows multiple servos, so each servo is assigned a unique ID number within the network. The control command issued by the controller contains ID information. Only the servo that matches the ID number can completely receive this command and return the response information.
The communication mode is serial asynchronous mode. One frame of data is divided into 1 start bit, 8 data bits and 1 stop bit. There is no parity bit, a total of 10 bits.
When some parameters of the memory table use a two-byte value range, the order of the two bytes is distinguished according to the servo model. The potentiometer type servo is in big-endian format (high byte first, low byte last), and the magnetic encoding type servo is in little-endian format (low byte first, high byte last). Each servo has slightly different functions, so please refer to the memory table of the specific model for actual control.

# 2 command frames
|prefix|ID number|Data length|Command|Parameters|Checksum|
|-|-|-|-|-|-|
|0xFF 0xFF|ID|Length|Instruction|Parameter1 ...Parameter N|Check Sum|

- Prefix: Two consecutive 0xFFs are received, indicating that a data packet has arrived.
ID number: Each servo has an ID number. The ID number range is 0~253, which is converted into hexadecimal 0x00~0xFD.
- Broadcast ID: ID number 254 is the broadcast ID. If the ID number sent by the controller is 254 (0xFE), all servos will receive the command. Except for the PING command, other commands will not return response information (the broadcast PING command cannot be used when multiple servos are connected on the bus).
- Data length: equal to the parameter N to be sent plus 2, that is, "N+2".
- Command: Data packet operation function code, see 4 command types for details.
- Parameters: In addition to instructions, additional control information needs to be supplemented. Parameters support a maximum of two-byte parameters representing a memory value. For the byte order, please refer to the memory control table in the servo manual (the byte order of different servo models is different).
- Checksum: Checksum Check Sum, the calculation method is as follows
Check Sum = ~ (ID + Length + Instruction + Parameter1 + ... Parameter N) If the calculated sum in the brackets exceeds 255, the lowest byte is taken, and "~" means inversion.

# 3 response frame
|prefix|ID number|Data length|status code|Parameters|Checksum|
|-|-|-|-|-|-|
|0xFF 0xFF|ID|Length|ERROR|Parameter1 ...Parameter N|Check Sum|

The returned response frame contains the current status of the servo, ERROR. If the current working status of the servo is not normal, it will be reflected through this byte (see the manual memory control table for the meaning of each status). If ERROR is 0, the servo has no error message.

# 4 command type
|Command|Function|value|Parameter length|
|-|-|-|-|
|PING (query)|Query work status|0x01|0|
|READ DATA (read)|Query the data in the control table|0x02|2|
|WRITE DATA (write)|Write data to the control table|0x03|not less than 2|
|REGWRITE DATA (asynchronous write)|Similar to WRITE DATA, but the control character does not act immediately after being written until the ACTION command arrives.|0x04|no less than 4|
|ACTION (perform asynchronous write)|Trigger REG WRITE writing action|0x05|0|
|SYCNREAD DATA (synchronous read)|Used to query multiple servos at the same time|0x82|not less than 3|
|SYCNWRITE DATA (synchronous write))|Used to control multiple servos at the same time|0x83|not less than 2|
|RESET (status reset)|Reset servo status (reset servo turns)|0x0A|0|
|Position calibration|Recalibrate the current position to the command value|0x0B|0|
|Parameter recovery command|Restore other parameters of the servo except the ID number.|0x06|0|
|Parameter backup command|Back up current parameters for recovery instructions|0x09|0|
|Restart command|Used to restart the servo|0x08|0|

## 4.1 Query status command PING
- Function: Read the working status of the servo
- Length: 0x02
- Command: 0x01
- Parameters: None
- The PING command uses the broadcast address, and the servo also returns response information.

**Example 1: Read the working status of the servo with ID number 1.**
Command frame: FF FF 01 02 01 FB (sent in hexadecimal format)
```language
prefix: FF FF
ID: 01
Length: 02
Command: 01
Checksum: FB
```

Response frame: FF FF 01 02 00 FC (hex display)
```language
prefix: FF FF
ID: 01
Length: 02
Status: 00
Checksum: FC
```

## 4.2 Read command READ DATA
- Function: Read data from the servo memory control table
- Length: 0x04
- Command: 0x02
- Parameter 1: The first address of the data read segment
- Parameter 2: Length of read data

**Example 2: Read the current position of the servo with ID 1 (low-order byte first, high-order byte last). The location parameter memory table address is 0X38, two consecutive bytes.**

Command frame: FF FF 01 04 02 38 02 BE (sent in hexadecimal format)
```language
prefix: FF FF
ID: 01
Length: 04
Command: 02
Parameters: 38 02(Current location address Read data length)
Checksum: BE
```

Response frame: FF FF 01 04 00 18 05 DD (hexadecimal display)
```language
prefix: FF FF
ID: 01
Length: 04
Status: 00
Parameters: 18 05
Checksum: DD
```
The two bytes of data read out are (little-endian structure): low-order byte L 0x18 and high-order byte H 0x05. The two bytes are synthesized into 16-bit data 0X0518. The current position is 1304 in decimal notation.

## 4.3 Write command WRITE DATA
- Function: Write data to the servo memory control table
- Length: N+2 (N is the parameter length)
- Command: 0x03
- Parameter 1: The first address of the data writing segment
- Parameter 2: Write the first data
- Parameter 3: Write the second data
...
- Parameter N: Write the nth data, N=n+1

**Example 3: Use the broadcast ID (0xFE) to set the ID of any servo to 1, and save the ID number in the memory table at the address 5.**
Command frame: FF FF FE 04 03 05 01 F4 (sent in hexadecimal)
```language
prefix: FF FF
ID: 01
Length: 04
Command: 03
Parameters: 05 01(ID Address new ID value)
Checksum: F4
```

Because the broadcast ID is used to send instructions, no data will be returned. In addition, the memory table EPROM has a protection lock switch, which needs to be turned off (set to 0) before modifying the ID, otherwise the example ID number will not be saved when the power is turned off. For detailed operations, please refer to the memory table or operation manual of the specific servo model.

**Example 4: Control the ID1 servo to rotate to position 2048 at a speed of 1000 steps per second. The first address of the memory table target location is 0x2A, so six consecutive bytes of data start to be written at address 0x2A.**

- Location data 0x0800(2048)
- Reserved data 0x0000(0)
- Speed data 0x03E8(1000)

Command frame: FF FF 01 09 03 2A 00 08 00 00 E8 03 D5 (sent in hexadecimal format)
```language
prefix: FF FF
ID: 01
Length: 09
Command: 03
Parameters:
2A(First address)
00 08(Position)
00 00(Reserved)
E8 03(Speed)
Checksum: D5
```

Response frame: FF FF 01 02 00 FC (hexadecimal display)
```language
prefix: FF FF
ID: 01
Length: 02
Status: 00
Checksum: FC
```
The return working status is 0, which means that the servo has received the command correctly and has started executing it. The ID of the sent command packet uses a non-broadcast ID (0xFE), so the servo will return a status packet after the command reception is completed.

## 4.4 Asynchronous write command REG WRITE
REG WRITE instruction is similar to WRITE DATA, except that the execution time is different. When the REG WRITE command frame is received, the received data is stored in the buffer for later use, and the asynchronous write flag register is set to 1. When the ACTION command is received, the stored command is finally executed.
- Length: N+2 (N is the parameter length)
- Command: 0x04
- Parameter 1: The first address of the area where data is to be written
- Parameter 2: The first data written
- Parameter 3: The second data written
- Parameter N: The nth data written, N=n+1

**Example 5: Control the servos from ID1 to ID10 to rotate to position 2048 at a speed of 1000 per second.**

```language
ID 1: Asynchronous write command frame: FF FF 01 09 04 2A 00 08 00 00 E8 03 D4
ID 1: Reply frame: FF FF 01 02 00 FC
ID 2: Asynchronous write command frame: FF FF 02 09 04 2A 00 08 00 00 E8 03 D3
ID 2: Reply frame: FF FF 02 02 00 FB
ID 3: Asynchronous write command frame: FF FF 03 09 04 2A 00 08 00 00 E8 03 D2
ID 3: Reply frame: FF FF 03 02 00 FA
ID 4: Asynchronous write command frame: FF FF 04 09 04 2A 00 08 00 00 E8 03 D1
ID 4: Reply frame: FF FF 04 02 00 F9
ID 5: Asynchronous write command frame: FF FF 05 09 04 2A 00 08 00 00 E8 03 D0
ID 5: Reply frame: FF FF 05 02 00 F8
ID 6: Asynchronous write command frame: FF FF 06 09 04 2A 00 08 00 00 E8 03 CF
ID 6: Reply frame: FF FF 06 02 00 F7
ID 7: Asynchronous write command frame: FF FF 07 09 04 2A 00 08 00 00 E8 03 CE
ID 7: Reply frame: FF FF 07 02 00 F6
ID 8: Asynchronous write command frame: FF FF 08 09 04 2A 00 08 00 00 E8 03 CD
ID 8: Reply frame: FF FF 08 02 00 F5
ID 9: Asynchronous write command frame: FF FF 09 09 04 2A 00 08 00 00 E8 03 CC
ID 9: Reply frame: FF FF 09 02 00 F4
ID10: Asynchronous write command frame: FF FF 0A 09 04 2A 00 08 00 00 E8 03 CB
ID10: Reply frame: FF FF 0A 02 00 F3
```

## 4.5 Execute asynchronous write instruction ACTION
- Function: trigger REG WRITE instruction
- Length: 0x02
- Command: 0x05
- Parameters: None

1. The ACTION command is very useful when controlling multiple servos at the same time.
2. When controlling multiple servos, use the ACTION command to make the first and last servos perform their respective actions at the same time without any delay.
3. When sending ACTION commands to multiple servos, the broadcast ID (0xFE) is used. Therefore, no data frame will be returned when sending this command.

**Example 6: After the asynchronous write command is sent to control the servos from ID1 to ID10 to rotate to the position of 2048 at a speed of 1000 per second, the asynchronous write command needs to be executed.**
```
Command frame: FF FF FE 02 05 FA
Response frame: None
```

## 4.6 Synchronous write command SYNC WRITE
- Function: Used to control multiple servos at the same time.
- ID: 0xFE
- Length: (L+1)*n+4 (L: length of data sent to each servo, n: number of servos)
- Command: 0x83
- Parameter 1: First address of written data
- Parameter 2: Length of written data (L)
- Parameter 3: ID number of the first servo
- Parameter 4: Write the first data of the first servo
- Parameter 5: Write the second data of the first servo
...
- Parameter L+3: Write the Lth data of the first servo
- Parameter L+4: ID number of the second servo
- Parameter L+5: Write the first data of the second servo
- Parameter L+6: Write the second data of the second servo
…
- Parameter 2L+4: Write the Lth data of the 2nd servo
…

Different from the REG WRITE+ACTION command, the real-time performance is higher than it. A SYNC WRITE command can modify the control table contents of multiple servos at one time, while the REG WRITE+ACTION command does it step by step. However, when using the SYNC WRITE instruction, the length of the data written and the first address where the data is saved must be the same.

**Example 7: Write the first address 0x2A of the four servos ID1-ID4 to the position 0x0800, the time 0X0000 and the speed 0x03E8 (the low-order byte is first, the high-order byte is last).**
Command frame: FF FF FE 20 83 2A 06 01 00 08 00 00 E8 03 02 00 08 00 00 E8 03 03 00 08 00 00 E8 03 04 00 08 00 00 E8 03 58 (sent in hex)
```language
prefix: FF FF
ID: FE
Valid data length: 20
Command: 83
Parameters:
2A 06(First address Data length)
01 00 08 00 00 E8 03(ID1 Steering gear command)
02 00 08 00 00 E8 03(ID2 Steering gear command)
03 00 08 00 00 E8 03(ID3 Steering gear command)
04 00 08 00 00 E8 03(ID4 Steering gear command)
Checksum: 58
```

## 4.7 Synchronous read command SYNC READ
- Function: Used to query multiple servos at the same time.
- ID: 0xFE
- Length: n+4 (n is the number of servos)
- Command: 0x82
- Parameter 1: The first address of reading data
- Parameter 2: Length of read data
- Parameter 3: ID number of the first servo
- Parameter 4: ID number of the second servo
…
- Parameter N: ID number of the nth servo, N=n+2

A SYNC READ command can query the control table contents of multiple servos at one time. The synchronous read command specifies the ID of the servos to be queried. The response packets returned by the servos are returned in the order of the IDs in the command packet. When using the SYNC READ command, the data length and first address of the data must be the same (this command is open to some serial bus servos).

**Example 8: Query the current position, current speed, current load, current voltage, and current temperature of 2 servos ID1-ID2 (first address 0x38, a total of 8 words of data, low-order byte first, high-order byte last).**

Command frame: FF FF FE 06 82 38 08 01 02 36
```language
prefix: FF FF
ID: FE
Length: 06
Command: 82
Parameters:
38 08(Data first address Data length)
01 02(ID01 ID02)
Checksum: 36
```

Response frame:
```language
ID01 servo: FF FF 01 0A 00 00 08 00 00 00 00 79 1E 55
ID02 servo: FF FF 02 0A 00 FF 07 00 00 00 00 77 23 53
```
The response frame can be decoded according to the read command

## 4.8 Status reset command RESET
- Function: Reset servo status (reset servo turns)
- Length: 0x02
- Command: 0x0A
- Parameters: None

**Example 9: Reset the servo, the ID number is 01.**
```language
Command frame: FF FF 01 02 0A F2(Send in hexadecimal)
Reply frame: FF FF 01 02 00 FC(Hexadecimal display)
```

## 4.9 Position calibration command
- Function: Recalibrate the current position to the set value
- Length: 0x02 or 0x04
- Command: 0x0B
- Parameter: None or set value

**Note: The position calibration command without parameters means that the current position is calibrated to the neutral position; the calibration command only supports some types of servos. Please refer to the table below for the support of servos.**

**Example 10: Recalibrate the current position to the center position.**
```language
Command frame: FF FF 01 02 0B F1(Send in hexadecimal)
Reply frame: FF FF 01 02 00 FC(Hexadecimal display)
```

**Example 11: The current position is recalibrated to 1024.**
Command frame: FF FF 01 04 0B 00 04 EB (sent in hexadecimal format)
```language
prefix: FF FF
ID: 01
Length: 04
Command: 0B
Setting value: 00 04(1024)
Checksum: EB
```

Response frame: FF FF 01 02 00 FC (hexadecimal display)
```language
prefix: FF FF
ID: 01
Length: 02
Status: 00
Checksum: FC
```

|Servo model|Firmware version|Effective conditions|Remarks|
|-|-|-|-|
|SMS servo|<=2.54|None|Support torque switch writing 128 to achieve neutral calibration|
|STS servo|>=3.10|None|Supports no-parameter and parameter-based commands, supports torque switch writing 128 to achieve neutral calibration|
|HLS servo|>=3.43|None|Supports no-parameter and parameter-based commands, does not support torque switch writing 128 to achieve neutral calibration|

## 4.10 Parameter recovery command
- Function: Restore other parameters of the servo except the ID number.
- Length: 0x02
- Command: 0x06
- Parameters: None

**Example 11: Restore servo parameters.**
```language
Command frame: FF FF 01 02 06 F6(Send in hexadecimal)
Reply frame: FF FF 01 02 00 FC(Hexadecimal display)
```
**Note: Unlock the eprom parameters before restoring the servo parameters.**

## 4.11 Parameter backup command
- Function: Parameter backup (used for parameter recovery instructions)
- Length: 0x02
- Command: 0x09
- Parameters: None

**Example 12: Backup servo parameters.**
```language
Command frame: FF FF 01 02 09 F3(Send in hexadecimal)
Reply frame: FF FF 01 02 00 FC(Hexadecimal display)
```
**Note: Unlock the eprom parameters before backing up the servo parameters.**

## 4.12 Restart command
- Function: Restart command (restart servo)
- Length: 0x02
- Command: 0x08
- Parameters: None

**Example 13: Restart the servo.**
```language
Command frame: FF FF 01 02 08 F4(Send in hexadecimal)
Response frame: None (restart time approx. 800ms)
```
**Note: Before restarting the servo, turn off the torque switch first**
