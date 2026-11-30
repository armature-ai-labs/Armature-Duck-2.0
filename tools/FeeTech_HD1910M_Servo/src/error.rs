//! error.rs —— Centrally define all ”error types” that may go wrong in this project.”
//!
//! [Rust Knowledge point: Error handling]
//! Rust No Java/Python Like that try/catch Exception mechanism, instead of ”possible failure””
//! Explicitly write function signature: return `Result<T, E>` —— Either get it successfully T, Either fail or get it E.
//! The caller must handle this Result(use match, if let, or `?` Operator passed upward),
//! Otherwise, the compiler will report an error directly. this is Rust The famous “compiler forces you to write robust code””.
//!
//! [Rust Knowledge point: Enumeration(enum)]
//! Rust enumeration ratio of C enums are much more powerful: each member can carry different types of data,
//! More like an ”algebraic data type”. Each error member below carries relevant contextual information.

use thiserror::Error;

/// Uniform error type for servo tools.
///
/// `#[derive(Error, Debug)]` is a ”derived macro”: let thiserror The library automatically provides
/// Implementation of the standard library `std::error::Error` trait(Features/Interface),
/// `#[error("...")]` in the annotation `{0}`, `{1}` The data carried by the enumeration members will be referenced..
#[derive(Error, Debug)]
pub enum ServoError {
    /// Serial port open/Read and write failed.`#[from]` Indicates that it can be used `?` put serialport Error
    /// Automatically convert to our error type, eliminating the need for handwritten conversion code.
    #[error("Serial port error: {0}")]
    Serial(#[from] serialport::Error),

    /// Standard IO Error (such as low-level error when reading the serial port)
    #[error("IO Error: {0}")]
    Io(#[from] std::io::Error),

    /// Timeout waiting for servo response —— The most common error: the line is not connected properly / ID Wrong / Wrong baud rate
    #[error("Response timeout: servo did not respond (check wiring, ID, Baud rate)")]
    Timeout,

    /// The checksum of the response packet is incorrect, indicating that there is interference on the line or the data is cut off.
    #[error("Response packet checksum error")]
    Checksum,

    /// The response packet format does not comply with the protocol (wrong frame header, unequal length))
    #[error("Response packet format error: {0}")]
    Malformed(String),

    /// The servo returned an error status word (voltage/Temperature/Current/Encoder exception),
    /// The first field is the original status byte, the second field is the parsed Chinese description.
    #[error("Servo report abnormality (Status word 0x{0:02X}): {1}")]
    ServoStatus(u8, String),

    /// The parameters entered by the user are illegal (out of range, register read-only, etc.)
    #[error("Parameter error: {0}")]
    InvalidParam(String),
}

/// [Rust Knowledge point: type alias]
/// Give long, commonly used types short names. Standard writing `Result<T, ServoError>`
/// In this project, the unified abbreviation is `Result<T>`.
/// Note that it ”covers” the standard library’s Result, This is Rust Common practice in the community.
pub type Result<T> = std::result::Result<T, ServoError>;
