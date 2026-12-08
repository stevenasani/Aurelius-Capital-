"""Investment Committee — AURELIUS CAPITAL (Fase 3, §13).

Voti direzionali indipendenti: ogni membro esprime il proprio voto
una sola volta, prima che il comitato calcoli il tally; il voto non
puo' essere modificato dopo (niente herding, niente consenso
artificiale). I dissensi sono conservati nel tally.

Valori di voto: strongly bullish (+2), bullish (+1), neutral (0),
bearish (-1), strongly bearish (-2), insufficient data (escluso dal
punteggio, contato a parte).

Voto direzionale e autorizzazione rischio sono SEPARATI:
- ``decide()`` produce lo stato della proposta (APPROVED / REJECTED /
  WAIT / VETOED / NO_QUORUM) dal consenso direzionale;
- ``authorize_risk()`` (solo Chief Risk Officer) imposta
  ``risk_authorized``; ``is_tradable()`` richiede ENTRAMBI.
- Chief Risk Officer e Data Integrity & Compliance Officer hanno
  veto indipendente: un veto attivo -> VETOED, e il CIO non puo'
  rimuoverlo (solo l'officer che l'ha apposto puo' toglierlo).

Il comitato NON crea mai segnali ne' trade: proposte, rifiuti e WAIT
sono registrati come tali (``record()``) e non si trasformano in
SimulatedFill. Quorum di default: maggioranza dei membri.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

VOTE_SCORES = {
    "strongly bullish": 2.0,
    "bullish": 1.0,
    "neutral": 0.0,
    "bearish": -1.0,
    "strongly bearish": -2.0,
}

VALID_VOTES = tuple(VOTE_SCORES) + ("insufficient data",)

VETO_OFFICERS = ("Chief Risk Officer", "Data Integrity & Compliance Officer")
RISK_OFFICER = "Chief Risk Officer"

# Membri di default del comitato (§3): 6 ruoli esistenti + Data
# Integrity Officer. Pesi uniformi (1.0) finche' non validati
# fuori campione per asset/regime (§13).
DEFAULT_MEMBERS = (
    ("CIO", "CIO"),
    ("Chief Economist", "Chief Economist"),
    ("Gold Analyst", "Gold Analyst"),
    ("Crypto Analyst", "Crypto Analyst"),
    ("Chief Risk Officer", "Chief Risk Officer"),
    ("Statistical Auditor", "Statistical Auditor"),
    ("Data Integrity Officer", "Data Integrity & Compliance Officer"),
)


class DirectionalVote(str, Enum):
    STRONGLY_BULLISH = "strongly bullish"
    BULLISH = "bullish"
    NEUTRAL = "neutral"
    BEARISH = "bearish"
    STRONGLY_BEARISH = "strongly bearish"
    INSUFFICIENT_DATA = "insufficient data"


@dataclass
class Member:
    name: str
    role: str
    weight: float = 1.0


@dataclass
class VoteRecord:
    member: str
    role: str
    vote: str
    rationale: str | None = None
    evidence: list[str] = field(default_factory=list)
    cast_at_utc: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Proposal:
    proposal_id: str
    title: str
    symbol: str
    direction: str  # "LONG" | "SHORT"
    payload: dict = field(default_factory=dict)
    state: str = "PROPOSED"
    votes: dict[str, VoteRecord] = field(default_factory=dict)
    vetoes: dict[str, str] = field(default_factory=dict)  # officer -> reason
    risk_authorized: bool = False
    risk_reason: str | None = None


class Committee:
    """Comitato di investimento con voti indipendenti e veto."""

    def __init__(
        self,
        members: list[Member] | None = None,
        quorum_n: int | None = None,
    ) -> None:
        if members is None:
            members = [Member(name=n, role=r) for n, r in DEFAULT_MEMBERS]
        self.members: dict[str, Member] = {m.name: m for m in members}
        if not self.members:
            raise ValueError("committee requires at least one member")
        self.quorum_n = (
            quorum_n if quorum_n is not None else len(self.members) // 2 + 1
        )
        self.proposals: dict[str, Proposal] = {}

    # --- Proposte ---------------------------------------------------------
    def submit_proposal(
        self,
        *,
        title: str,
        symbol: str,
        direction: str,
        payload: dict | None = None,
    ) -> Proposal:
        if direction.upper() not in ("LONG", "SHORT"):
            raise ValueError("direction must be LONG or SHORT")
        proposal = Proposal(
            proposal_id=str(uuid.uuid4()),
            title=title,
            symbol=symbol,
            direction=direction.upper(),
            payload=dict(payload or {}),
        )
        self.proposals[proposal.proposal_id] = proposal
        return proposal

    def _get(self, proposal_id: str) -> Proposal:
        try:
            return self.proposals[proposal_id]
        except KeyError:
            raise KeyError(f"unknown proposal_id: {proposal_id!r}") from None

    # --- Voti direzionali (indipendenti, una sola volta) -------------------
    def cast_vote(
        self,
        proposal_id: str,
        member_name: str,
        vote: str,
        rationale: str | None = None,
        evidence: list[str] | None = None,
    ) -> VoteRecord:
        proposal = self._get(proposal_id)
        member = self.members.get(member_name)
        if member is None:
            raise ValueError(f"unknown committee member: {member_name!r}")
        if vote not in VALID_VOTES:
            raise ValueError(f"invalid vote: {vote!r}; allowed: {VALID_VOTES}")
        if member_name in proposal.votes:
            raise ValueError(
                f"member {member_name!r} has already voted on this proposal"
            )
        record = VoteRecord(
            member=member_name,
            role=member.role,
            vote=vote,
            rationale=rationale,
            evidence=list(evidence or []),
        )
        proposal.votes[member_name] = record
        return record

    # --- Veto indipendente ---------------------------------------------------
    def veto(self, proposal_id: str, officer: str, reason: str) -> bool:
        """Appone il veto di un officer. Ritorna False se non autorizzato."""
        proposal = self._get(proposal_id)
        member = self.members.get(officer)
        if member is None or member.role not in VETO_OFFICERS:
            return False
        proposal.vetoes[member.role] = reason
        return True

    def clear_veto(self, proposal_id: str, officer: str) -> bool:
        """Rimuove il veto SOLO se chiesto dallo stesso officer.

        Il CIO (o chiunque altro) non puo' rimuovere il veto di CRO/Data:
        ritorna False e il veto resta attivo.
        """
        proposal = self._get(proposal_id)
        member = self.members.get(officer)
        if member is None or member.role not in proposal.vetoes:
            return False
        del proposal.vetoes[member.role]
        return True

    # --- Autorizzazione rischio (separata dal voto direzionale) --------------
    def authorize_risk(
        self, proposal_id: str, officer: str, approved: bool, reason: str | None = None
    ) -> bool:
        """Solo il CRO autorizza/nega il rischio. Ritorna False altrimenti."""
        proposal = self._get(proposal_id)
        member = self.members.get(officer)
        if member is None or member.role != RISK_OFFICER:
            return False
        proposal.risk_authorized = bool(approved)
        proposal.risk_reason = reason
        return True

    # --- Tally ----------------------------------------------------------------
    def tally(self, proposal_id: str) -> dict:
        """Conteggio dei voti: consenso, punteggio, quorum, dissensi."""
        proposal = self._get(proposal_id)
        votes = list(proposal.votes.values())
        n_cast = len(votes)
        insufficient = [v for v in votes if v.vote == "insufficient data"]
        directional = [v for v in votes if v.vote != "insufficient data"]
        weighted = sum(
            VOTE_SCORES[v.vote] * self.members[v.member].weight for v in directional
        )
        total_weight = sum(
            self.members[v.member].weight for v in directional
        )
        mean_score = (weighted / total_weight) if total_weight else None
        if insufficient and len(insufficient) * 2 > n_cast:
            consensus = "insufficient data"
        elif mean_score is None:
            consensus = "insufficient data"
        elif mean_score > 0.25:
            consensus = "bullish"
        elif mean_score < -0.25:
            consensus = "bearish"
        else:
            consensus = "neutral"
        # Dissensi: voti con segno opposto al consenso (esclusi i voti
        # "insufficient data" e i neutrali). Conservati, mai cancellati.
        dissents: list[str] = []
        if consensus in ("bullish", "bearish"):
            sign = 1.0 if consensus == "bullish" else -1.0
            dissents = [
                v.member
                for v in directional
                if VOTE_SCORES[v.vote] * sign < 0
            ]
        return {
            "proposal_id": proposal.proposal_id,
            "n_cast": n_cast,
            "n_members": len(self.members),
            "quorum_n": self.quorum_n,
            "quorum_met": n_cast >= self.quorum_n,
            "weighted_score": weighted,
            "mean_score": mean_score,
            "consensus": consensus,
            "n_insufficient_data": len(insufficient),
            "dissents": dissents,
            "vetoes": dict(proposal.vetoes),
            "risk_authorized": proposal.risk_authorized,
            "votes": {v.member: v.vote for v in votes},
        }

    # --- Decisione -------------------------------------------------------------
    def decide(self, proposal_id: str) -> Proposal:
        """Applica le regole e imposta lo stato della proposta.

        Ordine: veto -> quorum -> dati insufficienti -> consenso vs
        direzione della proposta. Lo stato APPROVED richiede il
        consenso nella direzione proposta; l'autorizzazione rischio
        resta separata (vedere ``is_tradable``).
        """
        proposal = self._get(proposal_id)
        if proposal.vetoes:
            proposal.state = "VETOED"
            return proposal
        result = self.tally(proposal_id)
        if not result["quorum_met"]:
            proposal.state = "NO_QUORUM"
            return proposal
        if result["consensus"] == "insufficient data":
            proposal.state = "WAIT"
            return proposal
        if result["consensus"] == "neutral":
            proposal.state = "WAIT"
            return proposal
        wanted = "bullish" if proposal.direction == "LONG" else "bearish"
        proposal.state = "APPROVED" if result["consensus"] == wanted else "REJECTED"
        return proposal

    def is_tradable(self, proposal_id: str) -> bool:
        """Tradable solo se APPROVED + rischio autorizzato + nessun veto."""
        proposal = self._get(proposal_id)
        return (
            proposal.state == "APPROVED"
            and proposal.risk_authorized
            and not proposal.vetoes
        )

    def record(self, proposal_id: str) -> dict:
        """Snapshot di registrazione della proposta (mai un trade)."""
        proposal = self._get(proposal_id)
        result = self.tally(proposal_id)
        return {
            "proposal_id": proposal.proposal_id,
            "title": proposal.title,
            "symbol": proposal.symbol,
            "direction": proposal.direction,
            "state": proposal.state,
            "tally": result,
            "risk_authorized": proposal.risk_authorized,
            "risk_reason": proposal.risk_reason,
            "tradable": self.is_tradable(proposal_id),
        }
