// Cấu hình frontend RentArbiter.
//
// Sau khi deploy contract (scripts/deploy.sh), dán địa chỉ contract vào đây.
//
//   CHAIN = "studio"  → dùng GenLayer Studio (studionet)
//   CHAIN = "simulator" → localnet/simulator

export const CONTRACT_ADDRESS = import.meta.env.VITE_CONTRACT_ADDRESS || "0xc11858f797E1D8FcA9B7FFA1B4E717f2209D550e";
export const CHAIN = import.meta.env.VITE_CHAIN || "studio";
