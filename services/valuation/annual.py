"""Annual FCFF model with the valuation Costco regression benchmark."""
from dataclasses import asdict, dataclass, replace
from math import isfinite

from .discount import present_value
from .terminal import TerminalInputs, gordon_pv


@dataclass(frozen=True)
class Base:
    revenue: float
    margin: float
    shares: float
    net_cash: float


@dataclass(frozen=True)
class Assumptions:
    g1: float = .08
    g10: float = .04
    marginT: float = .043
    tax: float = .247
    daPct: float = .009
    capexPct: float = .021
    nwcPct: float = 0
    wacc: float = .075
    tg: float = .03


def value(base, a):
    if (not all(isfinite(x) for x in (*asdict(base).values(), *asdict(a).values()))
            or base.shares <= 0 or base.revenue <= 0 or a.wacc <= 0
            or a.wacc <= a.tg + .0005 or min(a.g1, a.g10, a.tg) <= -1
            or not 0 <= a.tax <= 1 or min(a.daPct, a.capexPct) < 0):
        raise ValueError("Invalid annual DCF inputs")
    rows = []
    previous = base.revenue
    for year in range(1, 11):
        growth = a.g1 + (a.g10 - a.g1) * (year - 1) / 9
        revenue = previous * (1 + growth)
        margin = base.margin + (a.marginT - base.margin) * year / 10
        fcff = revenue * margin * (1 - a.tax) + revenue * a.daPct - revenue * a.capexPct - (revenue - previous) * a.nwcPct
        rows.append({"year": year, "revenue": revenue, "operating_margin": margin, "fcff": fcff})
        previous = revenue
    terminal = gordon_pv(TerminalInputs(rows[-1]["fcff"] * (1 + a.tg), a.wacc, a.tg))
    pv_terminal = terminal / (1 + a.wacc) ** 10
    enterprise = present_value((row["fcff"] for row in rows), a.wacc) + pv_terminal
    return {"per_share": (enterprise + base.net_cash) / base.shares, "enterprise_value": enterprise,
            "terminal_weight": pv_terminal / enterprise if enterprise else None, "forecast": rows}


def solve(fn, low, high):
    if low >= high:
        return None
    left, right = fn(low), fn(high)
    if abs(left) < 1e-9:
        return low
    if abs(right) < 1e-9:
        return high
    if (left > 0) == (right > 0):
        return None
    for _ in range(70):
        mid = (low + high) / 2
        diff = fn(mid)
        if abs(diff) < 1e-9:
            return mid
        if (diff > 0) == (left > 0):
            low, left = mid, diff
        else:
            high = mid
    return (low + high) / 2


def analyze(base, a, price=None):
    result = value(base, a)
    def grid(rows, cols, shift):
        cells = []
        for row in rows:
            values = []
            for col in cols:
                try:
                    values.append(value(base, shift(row, col))["per_share"])
                except ValueError:
                    values.append(None)
            cells.append(values)
        return {"rows": rows, "columns": cols, "values": cells}

    result["sensitivity"] = {
        "wacc_terminal_growth": grid([a.wacc + d for d in [-.01, -.005, 0, .005, .01]],
                                     [a.tg + d for d in [-.01, -.005, 0, .005, .01]],
                                     lambda w, t: replace(a, wacc=w, tg=t)),
        "growth_margin_shifts": grid([-.02, -.01, 0, .01, .02], [-.005, -.0025, 0, .0025, .005],
                                     lambda g, m: replace(a, g1=a.g1 + g, g10=a.g10 + g, marginT=a.marginT + m)),
    }
    if price is not None:
        if not isfinite(price) or price <= 0:
            raise ValueError("Price must be positive and finite")
        def gap(**inputs):
            return value(base, replace(a, **inputs))["per_share"] - price
        result["reverse_dcf"] = {
            "constant_growth": solve(lambda g: gap(g1=g, g10=g), -.05, .6),
            "wacc": solve(lambda w: gap(wacc=w), max(.001, a.tg + .001), .3),
            "terminal_margin": solve(lambda m: gap(marginT=m), .005, .25),
        }
    return result
