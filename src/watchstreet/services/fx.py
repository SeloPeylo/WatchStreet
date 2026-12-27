"""Exchange rates from the stored macro series; one table for charts and portfolio."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from watchstreet.analysis import macro as rules
from watchstreet.analysis.macro import Points
from watchstreet.models import MacroPoint

USD = "USD"
# listing currency -> (FRED series, True if the series is quoted as US dollars per unit)
FX: dict[str, tuple[str, bool]] = {
    "CAD": ("DEXCAUS", False),
    "AUD": ("DEXUSAL", True),
    "EUR": ("DEXUSEU", True),
}


@dataclass(frozen=True)
class Converted:
    amount: float
    rate_day: date | None  # day of the older rate used; None if no rate was needed


@dataclass(frozen=True)
class Rates:
    """Converts into the base currency. An unknown rate gives None, never the unconverted amount."""

    base: str
    usd_per_unit: dict[str, Points] = field(default_factory=dict)

    def convert(self, amount: float | None, currency: str, day: date) -> Converted | None:
        """At the last rate published on or before ``day``."""
        if amount is None or not currency:
            return None
        if currency == self.base:
            return Converted(amount, None)
        days: list[date] = []
        usd = [1.0, 1.0]
        for index, code in enumerate((currency, self.base)):
            if code == USD:
                continue
            hit = rules.value_on(self.usd_per_unit.get(code, []), day)
            if hit is None:
                return None
            days.append(hit[0])
            usd[index] = hit[1]
        return Converted(amount * usd[0] / usd[1], min(days))


def load_rates(session: Session, base: str, currencies: Iterable[str]) -> Rates:
    """The rates needed to bring ``currencies`` into ``base``, read with a single query."""
    foreign = {code for code in currencies if code and code != base}
    wanted = {FX[code][0]: code for code in foreign | {base} if code in FX} if foreign else {}
    points: dict[str, Points] = {code: [] for code in wanted.values()}
    if wanted:
        rows = session.execute(
            select(MacroPoint.series, MacroPoint.day, MacroPoint.value)
            .where(MacroPoint.series.in_(wanted))
            .order_by(MacroPoint.day)
        )
        for series, day, value in rows:
            code = wanted[series]
            if value > 0:
                points[code].append((day, value if FX[code][1] else 1 / value))
    return Rates(base, points)
