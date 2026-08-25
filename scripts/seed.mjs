// Seed three demo leases on studionet so the Explorer catalog has visible
// on-chain state from the moment the listing goes live.
//
// Usage (from frontend/ so genlayer-js resolves):
//   cd frontend
//   cp ../scripts/seed.mjs ./seed-run.mjs
//   export RENT_ARBITER_PRIVATE_KEY=0x<a funded studionet key>
//   export VITE_CONTRACT_ADDRESS=0x<deployed rent_arbiter contract>
//   node seed-run.mjs
//   rm seed-run.mjs
//
// Each lease is driven through open_lease -> submit_moveout_evidence ->
// open_dispute -> adjudicate and left in RESOLVED state. The script is
// idempotent: re-running it skips lease ids that are already RESOLVED/CLOSED.
//
// Rate-limited: paces itself to stay under the studionet public RPC cap
// (30 requests/minute per IP) with exponential backoff on hits.
//
// Requires ~5 GEN in the funder wallet (dust deposits + gas).

import { createClient, createAccount } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const CONTRACT = process.env.VITE_CONTRACT_ADDRESS;
const PK = process.env.RENT_ARBITER_PRIVATE_KEY;
if (!CONTRACT || !PK) {
  console.error("Set VITE_CONTRACT_ADDRESS and RENT_ARBITER_PRIVATE_KEY first.");
  process.exit(1);
}

const REPO_RAW = "https://raw.githubusercontent.com/phu1271997/RentArbiter/main/docs/samples/evidence";

const funder = createAccount(PK);
const client = createClient({ chain: studionet, account: funder });
console.log("Funder / landlord:", funder.address);

const LEASES = [
  {
    name: "Full refund — apartment returned in move-in condition",
    deposit: 1_000_000n,
    claim: 300_000,
    movein: {
      url: `${REPO_RAW}/lease0_movein.txt`,
      note: "Move-in inspection: freshly painted, refinished floors, everything clean.",
    },
    moveout: {
      url: `${REPO_RAW}/lease0_moveout.txt`,
      note: "Move-out inspection: unit returned in effectively move-in condition; only trivial wear.",
    },
  },
  {
    name: "Partial split — some real damage, mostly wear",
    deposit: 1_000_000n,
    claim: 400_000,
    movein: {
      url: `${REPO_RAW}/lease1_movein.txt`,
      note: "Move-in: new paint, new laminate, immaculate quartz counters.",
    },
    moveout: {
      url: `${REPO_RAW}/lease1_moveout.txt`,
      note: "Move-out: one wall scratch, one countertop burn, one carpet stain; rest is normal wear.",
    },
  },
  {
    name: "Landlord-favored — heavy damage far beyond ordinary wear",
    deposit: 1_500_000n,
    claim: 1_500_000,
    movein: {
      url: `${REPO_RAW}/lease2_movein.txt`,
      note: "Move-in: pristine post-renovation, brand new carpet, all appliances new.",
    },
    moveout: {
      url: `${REPO_RAW}/lease2_moveout.txt`,
      note: "Move-out: shredded wall, burnt floor, ruined carpet with pet damage, broken tiles, missing smoke detector.",
    },
  },
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Wrap any RPC-hitting call with retry on rate-limit errors.
async function rpc(label, fn, maxRetries = 30) {
  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      return await fn();
    } catch (e) {
      const msg = String(e?.details || e?.cause?.message || e?.message || e);
      const retryAfter = e?.cause?.data?.retry_after_seconds;
      if (/rate limit/i.test(msg)) {
        const wait = ((retryAfter ?? 5) + 3) * 1000;
        console.log(`     ${label} rate-limited, waiting ${wait / 1000}s (retry ${attempt + 1}/${maxRetries})…`);
        await sleep(wait);
        continue;
      }
      throw e;
    }
  }
  throw new Error(`Gave up on ${label} after rate-limit retries`);
}

async function readTotal() {
  return Number(await rpc("get_total_leases", () =>
    client.readContract({ address: CONTRACT, functionName: "get_total_leases", args: [] })
  ));
}

async function readLease(id) {
  try {
    const raw = await rpc(`get_lease(${id})`, () =>
      client.readContract({ address: CONTRACT, functionName: "get_lease", args: [id] })
    );
    return typeof raw === "string" ? JSON.parse(raw) : raw;
  } catch (e) {
    const blob = JSON.stringify(e?.cause?.data?.receipt?.genvm_result || {}) + " " + (e?.message || "");
    if (/Lease not found|not found|does not exist/i.test(blob)) return null;
    throw e;
  }
}

async function readLeaseIfExists(id) {
  const total = await readTotal();
  if (id >= total) return null;
  return readLease(id);
}

async function writeAndWait(label, fn, args, value = 0n) {
  console.log(`     tx ${label}…`);
  const hash = await rpc(`write ${label}`, () =>
    client.writeContract({ address: CONTRACT, functionName: fn, args, value })
  );
  console.log(`     hash: ${hash}`);
  // Pace at ~10s per poll = 6 req/min, well under the 30 cap.
  await rpc(`wait ${label}`, () =>
    client.waitForTransactionReceipt({
      hash,
      status: "FINALIZED",
      retries: 60,
      interval: 10000,
    })
  );
  // Small buffer so subsequent reads see the state.
  await sleep(4000);
  return hash;
}

const startTotal = await readTotal();
console.log("Initial next_id / total leases:", startTotal);

for (let i = 0; i < LEASES.length; i++) {
  const L = LEASES[i];
  const leaseId = startTotal + i;
  console.log(`\n── Lease ${leaseId} — ${L.name}`);

  let existing = await readLeaseIfExists(leaseId);
  if (existing && (existing.status === "RESOLVED" || existing.status === "CLOSED")) {
    console.log(`   already ${existing.status} — skipping.`);
    continue;
  }

  if (!existing) {
    const tenant = createAccount();
    console.log("   tenant (disposable):", tenant.address);
    await writeAndWait("open_lease", "open_lease",
      [tenant.address, L.movein.url, L.movein.note], L.deposit);
    existing = await readLease(leaseId);
    if (!existing) {
      console.log("   lease still not visible after finalization; sleeping 10s then retrying…");
      await sleep(10000);
      existing = await readLease(leaseId);
    }
    if (!existing) throw new Error(`Lease ${leaseId} never appeared on chain`);
  } else {
    console.log(`   lease already exists, status: ${existing.status}`);
  }

  if (existing.status === "OPEN") {
    await writeAndWait("submit_moveout_evidence", "submit_moveout_evidence",
      [leaseId, L.moveout.url, L.moveout.note]);
    existing = await readLease(leaseId);
  }

  if (existing.status === "MOVEOUT") {
    await writeAndWait("open_dispute", "open_dispute", [leaseId, L.claim]);
    existing = await readLease(leaseId);
  }

  if (existing.status === "DISPUTED") {
    console.log("   Adjudicate — AI Jury may take 1–3 minutes…");
    await writeAndWait("adjudicate", "adjudicate", [leaseId]);
    existing = await readLease(leaseId);
  }

  console.log(`   status: ${existing.status}`);
  console.log(`   landlord_award: ${existing.verdict_landlord_award}  tenant_refund: ${existing.verdict_tenant_refund}`);
  console.log(`   reason: ${(existing.verdict_reason || "").slice(0, 300)}`);
}

console.log(`\nDone. Explorer: https://explorer-studio.genlayer.com/address/${CONTRACT}`);
