#!/bin/sh
# Native compiler only; no Cargo dependencies. Set RUSTC to a pinned compiler.
set -eu
cd "$(dirname "$0")/.."
mkdir -p bin
"${RUSTC:-rustc}" --edition=2021 -C opt-level=s -C strip=symbols isolation/broker.rs -o bin/ominus-broker
"${RUSTC:-rustc}" --edition=2021 --crate-type=cdylib -C opt-level=s -C strip=symbols isolation/seal.rs -o bin/libominus_seal.so
