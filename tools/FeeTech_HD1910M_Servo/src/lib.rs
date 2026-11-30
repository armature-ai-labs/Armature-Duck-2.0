//! lib.rs —— Library target: Expose the servo drive capability as a ”library that can be reused by other programs”
//!
//! [Rust Knowledge point: one crate Can be ”program” and ”library” at the same time”]
//! Cargo Agreement:
//!   - src/main.rs  → Compile into executable file (binary target)
//!   - src/lib.rs   → Compile into a library (library target, which can be relied on by other projects)
//! Both can coexist in the same package! The benefits of doing this:
//!   - Our CLI Tools(main.rs)Continue to exist;
//!   - GUI Projects can depend on paths `path = "../FeeTech_HD1910M_Servo"` Use directly
//!     here protocol / registers / servo / error Module, **Zero code duplication**.
//!
//! This is exactly the reward of layered design: the underlying modules do not depend on main.rs any in CLI code,
//! So it can be directly reused by another ”front end” (graphical interface).
//!
//! The name of the library is in Cargo.toml of [lib] The segment is specified as feetech_servo
//! (Rust The identifier cannot contain `-`, So use underscore).

pub mod error;
pub mod protocol;
pub mod registers;
pub mod servo;
