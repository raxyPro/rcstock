from .short_straddle import ShortStraddle
from .sma_cross import SmaCross

# intraday option strategies (run by core.engine, live via run.py)
STRATEGIES = {"short_straddle": ShortStraddle}

# candle-based strategies (run by backtest.bar_engine)
BAR_STRATEGIES = {"sma_cross": SmaCross}
