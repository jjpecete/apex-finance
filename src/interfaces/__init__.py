"""APEX Trading Platform -- Interface contracts.

Re-exports all protocol interfaces, enums, and core dataclasses so
consumers can do:

    from src.interfaces import Signal, DataSnapshot, Strategy, ...
"""

from src.interfaces.backtest import (
    BacktestResult,
    BacktestRunner,
    StatisticalValidator,
    ValidationResult,
)
from src.interfaces.data import (
    CrossAssetData,
    DataProvider,
    DataSnapshot,
    IndicatorCalculator,
    IndicatorSet,
    MacroContext,
    OHLCVBar,
    SentimentData,
)
from src.interfaces.execution import (
    ExecutionResult,
    OrderExecutor,
    TradeRecord,
    TradeTracker,
)
from src.interfaces.llm import (
    CBClassification,
    CBClassifier,
    ConfidenceModulator,
    SentimentAnalyzer,
    SentimentResult,
    SimilarityFinder,
    SimilarityMatch,
)
from src.interfaces.risk import (
    PortfolioSnapshot,
    PositionSizer,
    PositionSizeResult,
    RiskManager,
)
from src.interfaces.signals import (
    ComponentScores,
    RegimeDetector,
    RegimeState,
    RegimeType,
    Signal,
    SignalDirection,
    SignalGenerator,
    SignalStatus,
)
from src.interfaces.strategies import (
    CandidateSignal,
    Strategy,
)

__all__ = [
    # backtest.py
    "BacktestResult",
    "BacktestRunner",
    # llm.py
    "CBClassification",
    "CBClassifier",
    # strategies.py
    "CandidateSignal",
    "ComponentScores",
    "ConfidenceModulator",
    "CrossAssetData",
    "DataProvider",
    "DataSnapshot",
    # execution.py
    "ExecutionResult",
    "IndicatorCalculator",
    "IndicatorSet",
    "MacroContext",
    # data.py
    "OHLCVBar",
    "OrderExecutor",
    "PortfolioSnapshot",
    # risk.py
    "PositionSizeResult",
    "PositionSizer",
    "RegimeDetector",
    "RegimeState",
    # signals.py
    "RegimeType",
    "RiskManager",
    "SentimentAnalyzer",
    "SentimentData",
    "SentimentResult",
    "Signal",
    "SignalDirection",
    "SignalGenerator",
    "SignalStatus",
    "SimilarityFinder",
    "SimilarityMatch",
    "StatisticalValidator",
    "Strategy",
    "TradeRecord",
    "TradeTracker",
    "ValidationResult",
]
