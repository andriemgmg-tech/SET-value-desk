"""
config.py - Central configuration for the Trinity valuation signal project.
"""

# ── Phase 1: 10-stock proof of concept ───────────────────────────────────────
TICKERS_PHASE1 = [
    "AOT.BK",    # Airports of Thailand
    "PTT.BK",    # PTT PCL (energy)
    "CPALL.BK",  # CP All (convenience retail)
    "ADVANC.BK", # Advanced Info Service (telecom)
    "KBANK.BK",  # Kasikorn Bank
    "SCB.BK",    # Siam Commercial Bank
    "SCC.BK",    # Siam Cement Group
    "GULF.BK",   # Gulf Energy Development
    "MINT.BK",   # Minor International (hospitality)
    "ASW.BK",    # A.S.W. (original focus stock)
]

# ── Phase 2: Full SET100 ──────────────────────────────────────────────────────
# Sourced from SET100 index constituents. All use Yahoo Finance .BK suffix.
# Tickers with no data or < 60 trading days will be skipped automatically.
TICKERS_SET100 = [
    # Banking & Finance
    "BBL.BK",    "KBANK.BK",  "SCB.BK",    "KTB.BK",    "TTB.BK",
    "TISCO.BK",  "TCAP.BK",   "MTC.BK",    "SAWAD.BK",  "TIDLOR.BK",
    "JMT.BK",    "AEONTS.BK",
    # Energy & Utilities
    "PTT.BK",    "PTTEP.BK",  "PTTGC.BK",  "TOP.BK",    "IRPC.BK",
    "BCP.BK",    "SPRC.BK",   "GULF.BK",   "GPSC.BK",   "EGCO.BK",
    "RATCH.BK",  "EA.BK",     "BANPU.BK",  "PTG.BK",
    # Telecom & Tech
    "ADVANC.BK", "TRUE.BK",   "INTUCH.BK", "DELTA.BK",  "KCE.BK",
    "HANA.BK",
    # Consumer & Retail
    "CPALL.BK",  "MAKRO.BK",  "HMPRO.BK",  "ROBINS.BK", "CRC.BK",
    "BJC.BK",    "GLOBAL.BK", "COM7.BK",   "DOHOME.BK", "SINGER.BK",
    # Food & Beverage
    "CPF.BK",    "TU.BK",     "OSP.BK",    "CBG.BK",    "SAPPE.BK",
    "GFPT.BK",
    # Property & Construction
    "LH.BK",     "QH.BK",     "SPALI.BK",  "ORI.BK",    "PS.BK",
    "AWC.BK",    "CPN.BK",    "WHA.BK",    "AMATA.BK",  "STEC.BK",
    "SCGP.BK",   "TOA.BK",
    # Transport & Logistics
    "AOT.BK",    "BTS.BK",    "BEM.BK",    "BAFS.BK",
    # Healthcare
    "BDMS.BK",   "BH.BK",     "CHG.BK",    "BCH.BK",
    # Industrials & Materials
    "SCC.BK",    "IVL.BK",    "SCCC.BK",   "TU.BK",
    # Media & Entertainment
    "VGI.BK",    "PLANB.BK",  "MAJOR.BK",  "ONEE.BK",
    # Tourism & Hospitality
    "MINT.BK",   "CENTEL.BK", "ERW.BK",
    # Petrochemicals
    "OR.BK",
    # Other / Small-cap focus
    "ASW.BK",    "MBK.BK",    "JMART.BK",  "PRM.BK",    "PSH.BK",
]

# Remove duplicates while preserving order
seen = set()
TICKERS_SET100 = [t for t in TICKERS_SET100 if not (t in seen or seen.add(t))]

# Active ticker list — switch between phases here
TICKERS = TICKERS_SET100

import datetime
START_DATE = "2020-01-01"
END_DATE   = datetime.date.today().strftime("%Y-%m-%d")  # always today

# ── Signal parameters ─────────────────────────────────────────────────────────

FORWARD_WINDOWS          = [5, 10, 20]   # trading days for win-rate calculation
PE_LOW_LOOKBACK_QUARTERS = 4             # quarters for "previous low" condition
MIN_SIGNAL_GAP           = 10            # min days between consecutive signals

# ── Benchmark ────────────────────────────────────────────────────────────────

BENCHMARK_TICKER = "THD"   # iShares MSCI Thailand ETF — best free proxy for SET50
