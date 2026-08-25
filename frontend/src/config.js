// RentArbiter frontend config.
//
// After deploying the contract, paste its address here or set
// VITE_CONTRACT_ADDRESS in the Vercel/Netlify build environment.
//
//   CHAIN = "studio"    -> GenLayer Studio Network (studionet)
//   CHAIN = "simulator" -> localnet / simulator

export const CONTRACT_ADDRESS = import.meta.env.VITE_CONTRACT_ADDRESS || "0x4600561eBA968441BD10c9433eDa97cdBc6Ede25";
export const CHAIN = import.meta.env.VITE_CHAIN || "studio";
