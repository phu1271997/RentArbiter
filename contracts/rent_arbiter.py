# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

import json
import typing
from dataclasses import dataclass


# =============================================================================
# RentArbiter - Decentralized security deposit dispute resolution
#
# Problem: Landlords often withhold deposits under vague "damage" claims.
# Tenants have no neutral, fast, and cheap forum to dispute this. RentArbiter
# turns each dispute into an on-chain AI Jury verdict:
#
#   1. Landlord opens a lease, escrowing the deposit in the contract.
#   2. At move-in: landlord uploads evidence of initial state (URL).
#   3. At move-out: both parties may add more evidence.
#   4. One party opens a dispute, specifying the claimed deduction.
#   5. AI Jury (validators running LLM) reads the evidence URLs directly,
#      distinguishing normal wear and tear from tenant-caused damage,
#      and decides the refund split with a reasoning.
#   6. Contract distributes funds based on the verdict (pull-payment).
#
# Why GenLayer: Subjective decisions on unstructured web data require on-chain
# LLM execution and web access, which is only possible on GenLayer.
#
# Storage note: evidence lists are persisted as JSON strings inside the Lease
# dataclass because DynArray cannot be constructed from a @dataclass __init__
# on this Studio build (DynArray() raises TypeError by design). JSON keeps the
# contract deployable while preserving the same on-chain semantics.
# =============================================================================


LEASE_OPEN = "OPEN"
LEASE_MOVEOUT = "MOVEOUT"
LEASE_DISPUTED = "DISPUTED"
LEASE_RESOLVED = "RESOLVED"
LEASE_CLOSED = "CLOSED"


@allow_storage
@dataclass
class Lease:
    landlord: Address
    tenant: Address
    deposit: u256
    status: str
    deduction_claimed: u256

    # JSON-serialized list of {"url": str, "note": str, "by": hex_address}
    movein_evidence_json: str
    moveout_evidence_json: str

    verdict_tenant_refund: u256
    verdict_landlord_award: u256
    verdict_reason: str

    withdrawable_tenant: u256
    withdrawable_landlord: u256


def _addr_hex(a: Address) -> str:
    try:
        return a.as_hex
    except Exception:
        return str(a)


class Contract(gl.Contract):
    leases: TreeMap[u256, Lease]
    next_id: u256
    owner: Address

    def __init__(self):
        self.next_id = u256(0)
        self.owner = gl.message.sender_address

    # -- Helpers --------------------------------------------------------------

    def _require(self, cond: bool, msg: str) -> None:
        if not cond:
            raise Exception(msg)

    def _get_lease(self, lease_id: u256) -> Lease:
        if lease_id not in self.leases:
            raise Exception("Lease not found")
        return self.leases[lease_id]

    def _append_evidence(self, existing_json: str, url: str, note: str, submitted_by: Address) -> str:
        try:
            items = json.loads(existing_json) if existing_json else []
        except Exception:
            items = []
        if not isinstance(items, list):
            items = []
        items.append({
            "url": url,
            "note": note,
            "by": _addr_hex(submitted_by),
        })
        return json.dumps(items)

    def _pay(self, recipient: Address, amount: u256) -> None:
        # Native GEN transfer via the standard emit_transfer pattern.
        gl.get_contract_at(recipient).emit_transfer(value=amount)

    # -- 1. Open lease & deposit escrow ---------------------------------------

    @gl.public.write.payable
    def open_lease(self, tenant: str, movein_url: str, movein_note: str) -> u256:
        deposit = gl.message.value
        self._require(deposit > u256(0), "Deposit must be greater than zero")
        self._require(len(movein_url) > 0, "Move-in evidence URL is required")

        tenant_addr = Address(tenant)
        landlord_addr = gl.message.sender_address
        self._require(tenant_addr != landlord_addr, "Tenant and landlord must differ")

        lease_id = self.next_id
        self.next_id = lease_id + u256(1)

        first_evidence = json.dumps([{
            "url": movein_url,
            "note": movein_note,
            "by": _addr_hex(landlord_addr),
        }])

        lease = Lease(
            landlord=landlord_addr,
            tenant=tenant_addr,
            deposit=deposit,
            status=LEASE_OPEN,
            deduction_claimed=u256(0),
            movein_evidence_json=first_evidence,
            moveout_evidence_json="[]",
            verdict_tenant_refund=u256(0),
            verdict_landlord_award=u256(0),
            verdict_reason="",
            withdrawable_tenant=u256(0),
            withdrawable_landlord=u256(0),
        )

        self.leases[lease_id] = lease
        return lease_id

    # -- 2. Add more move-in evidence (optional) ------------------------------

    @gl.public.write
    def add_movein_evidence(self, lease_id: u256, url: str, note: str) -> None:
        lease = self._get_lease(lease_id)
        sender = gl.message.sender_address
        self._require(
            sender == lease.landlord or sender == lease.tenant,
            "Only the landlord or tenant of this lease can add evidence",
        )
        self._require(lease.status == LEASE_OPEN, "Lease is not in OPEN state")
        self._require(len(url) > 0, "Evidence URL is required")
        lease.movein_evidence_json = self._append_evidence(
            lease.movein_evidence_json, url, note, sender
        )

    # -- 3. Submit move-out evidence ------------------------------------------

    @gl.public.write
    def submit_moveout_evidence(self, lease_id: u256, url: str, note: str) -> None:
        lease = self._get_lease(lease_id)
        sender = gl.message.sender_address
        self._require(
            sender == lease.landlord or sender == lease.tenant,
            "Only the landlord or tenant of this lease can submit move-out evidence",
        )
        self._require(
            lease.status == LEASE_OPEN or lease.status == LEASE_MOVEOUT,
            "Lease must be OPEN or in MOVEOUT to add move-out evidence",
        )
        self._require(len(url) > 0, "Evidence URL is required")
        lease.moveout_evidence_json = self._append_evidence(
            lease.moveout_evidence_json, url, note, sender
        )
        lease.status = LEASE_MOVEOUT

    # -- 4. Open dispute -> activates AI Jury ---------------------------------

    @gl.public.write
    def open_dispute(self, lease_id: u256, deduction_claimed: int) -> None:
        lease = self._get_lease(lease_id)
        sender = gl.message.sender_address
        self._require(
            sender == lease.landlord or sender == lease.tenant,
            "Only a party to this lease can open a dispute",
        )
        self._require(lease.status == LEASE_MOVEOUT, "Lease must be in MOVEOUT state")

        try:
            moveout_items = json.loads(lease.moveout_evidence_json)
        except Exception:
            moveout_items = []
        self._require(
            isinstance(moveout_items, list) and len(moveout_items) > 0,
            "Move-out evidence must be submitted before a dispute",
        )
        self._require(deduction_claimed >= 0, "Deduction claimed cannot be negative")
        claimed = u256(deduction_claimed)
        self._require(
            claimed <= lease.deposit,
            "Deduction claimed cannot exceed the deposit",
        )
        lease.deduction_claimed = claimed
        lease.status = LEASE_DISPUTED

    # -- 5. AI Jury adjudication ----------------------------------------------

    @gl.public.write
    def adjudicate(self, lease_id: u256) -> None:
        lease = self._get_lease(lease_id)
        self._require(lease.status == LEASE_DISPUTED, "Lease is not in DISPUTED state")

        # Read storage BEFORE the nondet block; nondet cannot touch storage.
        deposit_int = int(lease.deposit)
        claimed_int = int(lease.deduction_claimed)

        try:
            movein_list = json.loads(lease.movein_evidence_json)
        except Exception:
            movein_list = []
        try:
            moveout_list = json.loads(lease.moveout_evidence_json)
        except Exception:
            moveout_list = []

        def _render_all(evs):
            blocks = []
            for ev in evs:
                url = ev.get("url", "")
                note = ev.get("note", "")
                try:
                    page = gl.nondet.web.render(url, mode="text")
                except Exception:
                    page = "[UNREACHABLE: could not load this evidence URL]"
                blocks.append(
                    "URL: " + url + "\nNote: " + note
                    + "\nContent:\n" + page[:4000]
                )
            return "\n---\n".join(blocks) or "[none]"

        def leader_fn() -> typing.Any:
            movein_block = _render_all(movein_list)
            moveout_block = _render_all(moveout_list)

            prompt = f"""You are a neutral housing-deposit arbitrator. A landlord held a \
rental security deposit of {deposit_int} units and wants to deduct {claimed_int} \
units for claimed damage. Your job is to decide, fairly, how much of the deposit \
the TENANT should get back versus how much the LANDLORD may keep.

GOVERNING PRINCIPLE - distinguish NORMAL WEAR AND TEAR (tenant NOT liable) from \
ACTUAL DAMAGE caused by the tenant's negligence or misuse (tenant liable):
- Normal wear: faded paint, minor scuffs, worn carpet from ordinary use, small \
nail holes, loose fixtures from age, light dirt requiring routine cleaning.
- Tenant damage: large holes, broken fixtures, pet stains/odor, burns, unapproved \
alterations, filth far beyond ordinary cleaning, missing items present at move-in.
The landlord may only keep an amount PROPORTIONATE to genuine tenant-caused damage, \
never more than {claimed_int} and never more than the deposit {deposit_int}.

MOVE-IN CONDITION EVIDENCE (state of the unit when the tenant arrived):
{movein_block}

MOVE-OUT CONDITION EVIDENCE (state of the unit when the tenant left):
{moveout_block}

Compare the two states. If evidence is unreachable, weak, or contradictory, resolve \
ambiguity in favor of returning the deposit to the tenant (the deposit belongs to the \
tenant unless damage is clearly proven).

Respond with ONLY a JSON object, no markdown, no extra text:
{{
  "landlord_award": <integer units the landlord keeps, 0..{claimed_int}>,
  "tenant_refund": <integer units returned to tenant, = {deposit_int} - landlord_award>,
  "verdict": "<FULL_REFUND | PARTIAL | LANDLORD_FAVORED>",
  "reason": "<2-4 sentence plain-English justification grounded in the evidence>"
}}"""
            return gl.nondet.exec_prompt(prompt, response_format="json")

        def validator_fn(leader_res: typing.Any) -> bool:
            if not isinstance(leader_res, gl.vm.Return):
                return False
            try:
                leader = leader_res.calldata
                if isinstance(leader, (bytes, str)):
                    leader = json.loads(leader)
            except Exception:
                return False

            if not isinstance(leader, dict):
                return False
            if "landlord_award" not in leader or "tenant_refund" not in leader:
                return False
            try:
                l_award = int(leader["landlord_award"])
                t_refund = int(leader["tenant_refund"])
            except Exception:
                return False

            if l_award < 0 or t_refund < 0:
                return False
            if l_award > claimed_int:
                return False
            if l_award + t_refund != deposit_int:
                return False

            movein_block = _render_all(movein_list)
            moveout_block = _render_all(moveout_list)
            own_prompt = f"""You are independently reviewing a rental deposit dispute. \
Deposit {deposit_int} units, landlord claims {claimed_int} for damage. Based on the \
evidence, output ONLY a JSON object:
{{"fair_landlord_award": <integer 0..{claimed_int}>, "verdict": "<FULL_REFUND|PARTIAL|LANDLORD_FAVORED>"}}

Distinguish normal wear and tear (tenant not liable) from actual tenant damage. \
Resolve ambiguity toward refunding the tenant.

MOVE-IN EVIDENCE:
{movein_block}

MOVE-OUT EVIDENCE:
{moveout_block}"""
            try:
                own = gl.nondet.exec_prompt(own_prompt, response_format="json")
                if isinstance(own, (bytes, str)):
                    own = json.loads(own)
                own_award = int(own["fair_landlord_award"])
            except Exception:
                return True

            tolerance = max(1, deposit_int * 15 // 100)
            if abs(l_award - own_award) > tolerance:
                return False

            leader_favors_landlord = l_award * 2 > deposit_int
            own_favors_landlord = own_award * 2 > deposit_int
            near_split = (
                abs(l_award - deposit_int // 2) <= tolerance
                or abs(own_award - deposit_int // 2) <= tolerance
            )
            if not near_split and leader_favors_landlord != own_favors_landlord:
                return False

            return True

        result = gl.vm.run_nondet(leader_fn, validator_fn)

        verdict = result
        if isinstance(verdict, (bytes, str)):
            verdict = json.loads(verdict)

        l_award = u256(int(verdict["landlord_award"]))
        t_refund = u256(int(verdict["tenant_refund"]))
        reason = str(verdict.get("reason", ""))

        self._require(
            l_award + t_refund == lease.deposit,
            "Verdict does not conserve the deposit",
        )

        lease.verdict_landlord_award = l_award
        lease.verdict_tenant_refund = t_refund
        lease.verdict_reason = reason
        lease.withdrawable_landlord = l_award
        lease.withdrawable_tenant = t_refund
        lease.status = LEASE_RESOLVED

    # -- 6. Pull-payment withdrawal -------------------------------------------

    @gl.public.write
    def withdraw(self, lease_id: u256) -> None:
        lease = self._get_lease(lease_id)
        self._require(
            lease.status == LEASE_RESOLVED or lease.status == LEASE_CLOSED,
            "Lease has no resolved verdict to withdraw",
        )
        sender = gl.message.sender_address

        if sender == lease.tenant:
            amount = lease.withdrawable_tenant
            self._require(amount > u256(0), "Nothing to withdraw for tenant")
            lease.withdrawable_tenant = u256(0)
            self._pay(lease.tenant, amount)
        elif sender == lease.landlord:
            amount = lease.withdrawable_landlord
            self._require(amount > u256(0), "Nothing to withdraw for landlord")
            lease.withdrawable_landlord = u256(0)
            self._pay(lease.landlord, amount)
        else:
            raise Exception("Only a party to this lease can withdraw")

        if lease.withdrawable_tenant == u256(0) and lease.withdrawable_landlord == u256(0):
            lease.status = LEASE_CLOSED

    # -- Read-only views ------------------------------------------------------

    @gl.public.view
    def get_lease(self, lease_id: u256) -> str:
        lease = self._get_lease(lease_id)
        try:
            movein = json.loads(lease.movein_evidence_json)
        except Exception:
            movein = []
        try:
            moveout = json.loads(lease.moveout_evidence_json)
        except Exception:
            moveout = []
        return json.dumps({
            "landlord": _addr_hex(lease.landlord),
            "tenant": _addr_hex(lease.tenant),
            "deposit": int(lease.deposit),
            "status": lease.status,
            "deduction_claimed": int(lease.deduction_claimed),
            "verdict_tenant_refund": int(lease.verdict_tenant_refund),
            "verdict_landlord_award": int(lease.verdict_landlord_award),
            "verdict_reason": lease.verdict_reason,
            "withdrawable_tenant": int(lease.withdrawable_tenant),
            "withdrawable_landlord": int(lease.withdrawable_landlord),
            "movein_evidence": movein,
            "moveout_evidence": moveout,
        })

    @gl.public.view
    def get_total_leases(self) -> int:
        return int(self.next_id)
