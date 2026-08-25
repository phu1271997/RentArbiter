#!/usr/bin/env bash
# Deploy RentArbiter to GenLayer.
#
# The primary target for this project is Studio (studionet) — deploy via the
# Studio UI at https://studio.genlayer.com/run-debug (see README section 5).
# This script exists for the localnet development loop and for anyone who
# later wants to target a testnet build.
#
# Prerequisites:
#   1. npm install -g genlayer
#   2. genlayer keygen  (or import an existing key)
#
# Recommended order (per docs/COMMON_ERRORS.md):
#   - Deploy sanity/storage_test.py first to confirm the environment.
#   - Then deploy contracts/rent_arbiter.py.

set -euo pipefail

NETWORK="${1:-localnet}"   # 'localnet', or a specific testnet id if you know what you're doing

echo "==> Deploying sanity contract first (sanity/storage_test.py)"
genlayer deploy \
  --contract sanity/storage_test.py \
  --network "$NETWORK"

echo ""
echo "==> Sanity OK. Deploying main contract (contracts/rent_arbiter.py)"
genlayer deploy \
  --contract contracts/rent_arbiter.py \
  --network "$NETWORK"

echo ""
echo "==> Done. Copy the contract address printed above into frontend/src/config.js (or set VITE_CONTRACT_ADDRESS in your build env)."
