"""Terugleverprijs per uur: saldering tot 2027, daarna beursprijs plus ZonneBonus.

Budget Thuis geeft de ZonneBonus in vaste tijdvakken per maand
(https://www.budgetthuis.nl/energie/ZonneBonus). Die tabel staat hieronder.

Bevat geen Home Assistant-imports, zodat het met gewone pytest te testen is,
net als pricing.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time

from .const import PRICE_DECIMALS, SALDERING_END_YEAR
from .parser import AMSTERDAM, HourPrice

# Tijdvak van de ZonneBonus per maand (begin, einde), in Nederlandse kloktijd.
BONUS_WINDOWS: dict[int, tuple[time, time]] = {
    1: (time(9), time(17)),
    2: (time(8), time(18)),
    3: (time(7), time(19)),
    4: (time(7), time(21)),
    5: (time(6), time(21)),
    6: (time(5), time(22)),
    7: (time(6), time(22)),
    8: (time(6), time(21)),
    9: (time(7), time(20)),
    10: (time(8), time(19)),
    11: (time(8), time(17)),
    12: (time(9), time(17)),
}


@dataclass(frozen=True)
class ExportConfig:
    """De instellingen van de ZonneBonus.

    bonus_percent 0 zet de bonus uit; de terugleverprijs is dan de beursprijs.
    De bonus geldt van bonus_from tot en met bonus_until (None = geen einde).
    """

    bonus_percent: float
    bonus_max_beursprijs: float
    bonus_from: date
    bonus_until: date | None = None

    def in_bonus_period(self, day: date) -> bool:
        """Valt deze dag binnen de ingestelde periode van de ZonneBonus?"""
        return self.bonus_from <= day and (
            self.bonus_until is None or day <= self.bonus_until
        )


def _in_bonus_window(hour: HourPrice) -> bool:
    """Valt het hele uur binnen het tijdvak van de ZonneBonus?"""
    start = hour.start.astimezone(AMSTERDAM)
    end = hour.end.astimezone(AMSTERDAM)
    window_start, window_end = BONUS_WINDOWS[start.month]
    # Een uur dat om middernacht eindigt, telt als einde 24:00 van die dag.
    end_time = time.max if end.date() > start.date() else end.time()
    return window_start <= start.time() and end_time <= window_end


def calculate_export_price(
    hour: HourPrice, contract_price: float | None, config: ExportConfig
) -> float | None:
    """De opbrengst van één teruggeleverde kWh in dit uur.

    Met saldering (voor 2027) is dat de contractprijs van het uur. Daarna de
    beursprijs, plus de ZonneBonus binnen de ingestelde periode, binnen het
    tijdvak en bij een positieve beursprijs. Geeft None als de benodigde prijs
    ontbreekt.
    """
    start = hour.start.astimezone(AMSTERDAM)
    if start.year < SALDERING_END_YEAR:
        return contract_price

    beursprijs = hour.commodity_net
    if beursprijs is None:
        return None

    bonus = 0.0
    if (
        beursprijs > 0
        and config.in_bonus_period(start.date())
        and _in_bonus_window(hour)
    ):
        bonus = (
            config.bonus_percent / 100 * min(beursprijs, config.bonus_max_beursprijs)
        )
    return round(beursprijs + bonus, PRICE_DECIMALS)
