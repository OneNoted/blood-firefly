# Firefly

Scan a multiplexed LED matrix with a fixed memory budget and a timer-driven controller written in Blood.

## Build

Run `sh tools/bootstrap.sh` to build the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter. You need Git, Cargo and Rust with the 2024 edition on Linux.

```sh
.tools/blood check
.tools/blood test
.tools/blood run -- --help
```
