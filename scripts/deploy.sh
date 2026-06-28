#!/usr/bin/env bash
# Deploy RentArbiter lên GenLayer testnet Bradbury (hoặc localnet).
#
# Yêu cầu trước:
#   1. Cài GenLayer CLI:   npm install -g genlayer
#   2. Có account + testnet GEN từ faucet:  https://www.genlayer.com/testnet
#   3. genlayer keygen / import account
#
# Quy trình KHUYẾN NGHỊ (theo docs/COMMON_ERRORS.md):
#   - Deploy storage_test.py TRƯỚC để chắc môi trường ổn.
#   - Rồi mới deploy rent_arbiter.py.

set -euo pipefail

NETWORK="${1:-testnet-asimov}"   # truyền 'localnet' để chạy local

echo "==> Deploying sanity contract first (storage_test.py)"
genlayer deploy \
  --contract sanity/storage_test.py \
  --network "$NETWORK"

echo ""
echo "==> Sanity OK. Deploying main contract (rent_arbiter.py)"
genlayer deploy \
  --contract contracts/rent_arbiter.py \
  --network "$NETWORK"

echo ""
echo "==> Done. Copy địa chỉ contract in ra ở trên vào frontend/src/config.js"
