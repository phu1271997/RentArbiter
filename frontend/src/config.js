// RentArbiter frontend config.
//
// After deploying the contract, paste its address here or set
// VITE_CONTRACT_ADDRESS in the Vercel/Netlify build environment.
//
//   CHAIN = "studio"    -> GenLayer Studio Network (studionet)
//   CHAIN = "simulator" -> localnet / simulator

export const CONTRACT_ADDRESS = import.meta.env.VITE_CONTRACT_ADDRESS || "0xcF2Db5dF30200eF309b3451118BF0A8dc9E31E92";
export const CHAIN = import.meta.env.VITE_CHAIN || "studio";
