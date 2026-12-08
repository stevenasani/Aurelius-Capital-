"""Test Investment Committee — AURELIUS CAPITAL (Fase 3, §13).

Importa il modulo reale (``backend.app.committee``). Voti e proposte
sono DEMO: verificano le regole deterministiche (quorum, veto,
separazione voto direzionale / autorizzazione rischio, dissensi).
Il comitato non crea mai segnali ne' trade.
"""

import pytest

from backend.app.committee import Committee


def _committee() -> Committee:
    return Committee()


def _proposal(committee, direction="LONG"):
    return committee.submit_proposal(
        title="DEMO: long BTC/USD",
        symbol="BTC/USD",
        direction=direction,
        payload={"signal_id": "SIG-DEMO-1"},
    )


def _vote(committee, proposal, member, vote):
    return committee.cast_vote(proposal.proposal_id, member, vote)


# --- Consenso e approvazione ------------------------------------------------------

def test_bullish_consensus_approves_long():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "bullish")
    _vote(c, p, "Chief Economist", "bullish")
    _vote(c, p, "Gold Analyst", "strongly bullish")
    _vote(c, p, "Crypto Analyst", "neutral")
    decided = c.decide(p.proposal_id)
    assert decided.state == "APPROVED"
    assert c.tally(p.proposal_id)["consensus"] == "bullish"
    assert c.tally(p.proposal_id)["mean_score"] == 1.0
    # Voto direzionale e autorizzazione rischio sono separati:
    # APPROVED ma non tradable finche' il CRO non autorizza.
    assert c.is_tradable(p.proposal_id) is False
    assert c.authorize_risk(p.proposal_id, "Chief Risk Officer", True, "within limits") is True
    assert c.is_tradable(p.proposal_id) is True


def test_bearish_consensus_rejects_long():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "bearish")
    _vote(c, p, "Chief Economist", "bearish")
    _vote(c, p, "Gold Analyst", "strongly bearish")
    _vote(c, p, "Crypto Analyst", "bearish")
    assert c.decide(p.proposal_id).state == "REJECTED"
    assert c.is_tradable(p.proposal_id) is False


def test_bearish_consensus_approves_short():
    c = _committee()
    p = _proposal(c, direction="SHORT")
    _vote(c, p, "CIO", "bearish")
    _vote(c, p, "Chief Economist", "strongly bearish")
    _vote(c, p, "Gold Analyst", "bearish")
    _vote(c, p, "Crypto Analyst", "neutral")
    assert c.decide(p.proposal_id).state == "APPROVED"


def test_neutral_consensus_is_wait():
    c = _committee()
    p = _proposal(c)
    for member in ("CIO", "Chief Economist", "Gold Analyst", "Crypto Analyst"):
        _vote(c, p, member, "neutral")
    assert c.decide(p.proposal_id).state == "WAIT"
    assert c.is_tradable(p.proposal_id) is False


def test_insufficient_data_majority_is_wait():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "insufficient data")
    _vote(c, p, "Chief Economist", "insufficient data")
    _vote(c, p, "Gold Analyst", "insufficient data")
    _vote(c, p, "Crypto Analyst", "bullish")
    assert c.decide(p.proposal_id).state == "WAIT"
    assert c.tally(p.proposal_id)["consensus"] == "insufficient data"


def test_no_quorum_without_enough_votes():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "bullish")
    _vote(c, p, "Chief Economist", "bullish")
    assert c.decide(p.proposal_id).state == "NO_QUORUM"
    assert c.tally(p.proposal_id)["quorum_met"] is False


# --- Veto indipendente --------------------------------------------------------------

def test_cro_veto_blocks_and_cio_cannot_clear_it():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "bullish")
    _vote(c, p, "Chief Economist", "bullish")
    _vote(c, p, "Gold Analyst", "strongly bullish")
    _vote(c, p, "Crypto Analyst", "bullish")
    assert c.veto(p.proposal_id, "Chief Risk Officer", "daily limit") is True
    assert c.decide(p.proposal_id).state == "VETOED"
    assert c.is_tradable(p.proposal_id) is False
    # Il CIO non puo' rimuovere il veto del CRO.
    assert c.clear_veto(p.proposal_id, "CIO") is False
    assert c.decide(p.proposal_id).state == "VETOED"
    # Solo il CRO puo' toglierlo; poi la decisione torna APPROVED.
    assert c.clear_veto(p.proposal_id, "Chief Risk Officer") is True
    assert c.decide(p.proposal_id).state == "APPROVED"


def test_data_officer_veto_blocks():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "bullish")
    _vote(c, p, "Chief Economist", "bullish")
    _vote(c, p, "Gold Analyst", "bullish")
    _vote(c, p, "Crypto Analyst", "bullish")
    assert c.veto(p.proposal_id, "Data Integrity Officer", "stale data") is True
    assert c.decide(p.proposal_id).state == "VETOED"


def test_veto_and_risk_authorization_only_by_officers():
    c = _committee()
    p = _proposal(c)
    assert c.veto(p.proposal_id, "CIO", "not my role") is False
    assert c.authorize_risk(p.proposal_id, "CIO", True) is False
    assert c.authorize_risk(p.proposal_id, "Gold Analyst", True) is False
    assert c.is_tradable(p.proposal_id) is False


# --- Dissensi e indipendenza dei voti -------------------------------------------------

def test_dissents_are_preserved_in_tally():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "bullish")
    _vote(c, p, "Chief Economist", "bullish")
    _vote(c, p, "Gold Analyst", "strongly bullish")
    _vote(c, p, "Crypto Analyst", "bearish")
    _vote(c, p, "Statistical Auditor", "neutral")
    tally = c.tally(p.proposal_id)
    assert tally["consensus"] == "bullish"
    assert set(tally["dissents"]) == {"Crypto Analyst"}


def test_duplicate_vote_rejected():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "bullish")
    with pytest.raises(ValueError):
        _vote(c, p, "CIO", "bearish")


def test_unknown_member_and_invalid_vote_rejected():
    c = _committee()
    p = _proposal(c)
    with pytest.raises(ValueError):
        _vote(c, p, "Nobody", "bullish")
    with pytest.raises(ValueError):
        _vote(c, p, "CIO", "moon")


def test_record_never_creates_a_trade():
    c = _committee()
    p = _proposal(c)
    _vote(c, p, "CIO", "neutral")
    _vote(c, p, "Chief Economist", "neutral")
    _vote(c, p, "Gold Analyst", "neutral")
    _vote(c, p, "Crypto Analyst", "neutral")
    c.decide(p.proposal_id)
    record = c.record(p.proposal_id)
    assert record["state"] == "WAIT"
    assert record["tradable"] is False
    assert "fills" not in record
    assert "pnl_net" not in record
    assert "signal" not in record
