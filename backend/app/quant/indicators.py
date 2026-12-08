"""Indicatori quantitativi — AURELIUS CAPITAL.

Tutti gli indicatori lavorano su ``float`` e ritornano ``None`` (= N/D) su
input insufficienti o denominatore zero; non sollevano mai eccezioni su
input vuoti o malformati (liste vuote, lunghezze diverse, periodi invalidi).
Nessun dato inventato: ogni valore deriva esclusivamente dagli input.
"""

from __future__ import annotations


def vwap(prices: list[float], volumes: list[float]) -> float | None:
    """Volume-Weighted Average Price.

    Formula: ``VWAP = somma(p_i * v_i) / somma(v_i)``.

    Ritorna ``None`` se le liste sono vuote, hanno lunghezze diverse o la
    somma dei volumi e' zero.
    """
    if not prices or not volumes or len(prices) != len(volumes):
        return None
    total_volume = sum(volumes)
    if total_volume == 0:
        return None
    return sum(p * v for p, v in zip(prices, volumes)) / total_volume


def atr_wilder(
    highs: list[float], lows: list[float], closes: list[float], period: int = 14
) -> float | None:
    """Average True Range di Wilder.

    True Range per la barra ``i`` (``i >= 1``)::

        TR_i = max(high_i - low_i,
                   |high_i - close_{i-1}|,
                   |low_i - close_{i-1}|)

    Per la prima barra ``TR_0 = high_0 - low_0`` (nessun close precedente).

    Primo ATR = media dei primi ``period`` True Range; poi, per ogni barra
    successiva, smoothing di Wilder::

        ATR_t = (ATR_{t-1} * (period - 1) + TR_t) / period

    Ritorna ``None`` se ``len < period + 1`` (servono almeno ``period``
    TR per il primo ATR e una barra in piu' per applicare lo smoothing),
    se le liste hanno lunghezze diverse o se ``period < 1``.
    """
    if period < 1:
        return None
    if not highs or not lows or not closes:
        return None
    if len(highs) != len(lows) or len(highs) != len(closes):
        return None
    if len(highs) < period + 1:
        return None

    true_ranges = [highs[0] - lows[0]]
    for i in range(1, len(highs)):
        true_ranges.append(
            max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
        )

    atr = sum(true_ranges[:period]) / period
    for tr in true_ranges[period:]:
        atr = (atr * (period - 1) + tr) / period
    return atr


def efficiency_ratio(prices: list[float], n: int = 12) -> float | None:
    """Efficiency Ratio (Kaufman).

    Formula, con ``P_t`` ultimo prezzo della serie::

        ER = |P_t - P_{t-n}| / somma(|P_i - P_{i-1}| per gli ultimi n step)

    ER in [0, 1]: 1 = movimento perfettamente direzionale, 0 = rumore puro
    (nessun spostamento netto).

    Ritorna ``None`` se ``len < n + 1``, se ``n < 1`` o se il denominatore
    (somma delle variazioni assolute) e' zero (prezzi costanti).
    """
    if n < 1:
        return None
    if not prices or len(prices) < n + 1:
        return None
    net_change = abs(prices[-1] - prices[-1 - n])
    total_movement = sum(
        abs(prices[i] - prices[i - 1]) for i in range(len(prices) - n, len(prices))
    )
    if total_movement == 0:
        return None
    return net_change / total_movement


def volume_profile(
    prices: list[float], volumes: list[float], bins: int = 10
) -> dict | None:
    """Volume Profile: istogramma del volume per fascia di prezzo.

    Il range [min(prezzi), max(prezzi)] e' diviso in ``bins`` intervalli di
    uguale ampiezza; ogni volume e' assegnato al bin del suo prezzo.

    - ``poc`` (Point of Control): centro del bin con il volume massimo.
    - ``vah`` / ``val`` (Value Area High / Low): limiti della value area,
      cioe' l'insieme di bin contigui che, espandendosi dal POC verso
      l'esterno (aggiungendo di volta in volta il bin adiacente con volume
      maggiore), raggiunge almeno il 70% del volume totale. ``vah`` e' il
      limite superiore del bin piu' alto della value area, ``val`` il
      limite inferiore del bin piu' basso.
    - ``total_volume``: somma dei volumi.

    Ritorna ``None`` se gli input sono vuoti, hanno lunghezze diverse, se
    ``bins < 1`` o se il volume totale e' zero (o negativo).
    """
    if not prices or not volumes or len(prices) != len(volumes):
        return None
    if bins < 1:
        return None
    total_volume = sum(volumes)
    if total_volume <= 0:
        return None

    low = min(prices)
    high = max(prices)
    if high == low:
        # Prezzo unico: un solo bin significativo.
        return {"poc": float(low), "vah": float(high), "val": float(low),
                "total_volume": float(total_volume)}

    width = (high - low) / bins
    bin_volumes = [0.0] * bins
    for price, volume in zip(prices, volumes):
        idx = int((price - low) / width)
        if idx >= bins:  # prezzo == high cade nell'ultimo bin
            idx = bins - 1
        bin_volumes[idx] += volume

    poc_idx = max(range(bins), key=lambda i: bin_volumes[i])
    poc = low + (poc_idx + 0.5) * width

    # Espansione della value area dal POC fino al 70% del volume totale.
    target_volume = 0.70 * total_volume
    included_volume = bin_volumes[poc_idx]
    lo_idx = hi_idx = poc_idx
    while included_volume < target_volume and (lo_idx > 0 or hi_idx < bins - 1):
        left_vol = bin_volumes[lo_idx - 1] if lo_idx > 0 else -1.0
        right_vol = bin_volumes[hi_idx + 1] if hi_idx < bins - 1 else -1.0
        if left_vol >= right_vol and lo_idx > 0:
            lo_idx -= 1
            included_volume += bin_volumes[lo_idx]
        elif hi_idx < bins - 1:
            hi_idx += 1
            included_volume += bin_volumes[hi_idx]
        else:  # pragma: no cover - raggiungibile solo se un lato esaurito
            lo_idx -= 1
            included_volume += bin_volumes[lo_idx]

    vah = low + (hi_idx + 1) * width
    val = low + lo_idx * width
    return {"poc": float(poc), "vah": float(vah), "val": float(val),
            "total_volume": float(total_volume)}


def reward_risk(entry: float, stop: float, target: float) -> float | None:
    """Reward/Risk di un trade.

    Formula: ``R/R = |target - entry| / |entry - stop|``.

    Ritorna ``None`` se ``stop == entry`` (denominatore zero: rischio
    indefinito).
    """
    risk = abs(entry - stop)
    if risk == 0:
        return None
    return abs(target - entry) / risk
