"""Adapter: wraps MetaLabelModel to match the MetaLabeler Protocol."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import structlog

if TYPE_CHECKING:
    from src.interfaces.data import DataSnapshot
    from src.interfaces.strategies import CandidateSignal

logger = structlog.get_logger(__name__)

_DEFAULT_MODEL_PATH = "models/meta_label_rf.joblib"
_DEFAULT_PROBABILITY = Decimal("0.60")


class MetaLabelAdapter:
    """Adapt MetaLabelModel (numpy-based) to the MetaLabeler Protocol.

    Extracts features from CandidateSignal + DataSnapshot and passes
    them as a numpy array to MetaLabelModel.predict_probability().

    If no trained model file exists, returns a default P(profit) of 0.60.
    """

    def __init__(self, model_path: str = _DEFAULT_MODEL_PATH) -> None:
        self._model = None
        self._model_path = model_path

        if Path(model_path).exists():
            try:
                from src.meta_labeling.model import MetaLabelModel

                self._model = MetaLabelModel()
                self._model.load(model_path)
                logger.info("meta_label_model_loaded", path=model_path)
            except Exception:
                logger.info("meta_label_model_load_failed_using_default")
                self._model = None
        else:
            logger.info("meta_label_model_not_found_using_default", path=model_path)

    def predict_probability(
        self, candidate: CandidateSignal, snapshot: DataSnapshot
    ) -> Decimal:
        """Extract features and predict P(profit).

        Features: rsi_14, bb_position, macd_histogram, hour_of_day,
                  vrp_zscore, volume_delta.
        """
        if self._model is None:
            return _DEFAULT_PROBABILITY

        try:
            features = self._extract_features(candidate, snapshot)
            x = np.array([features])
            probs = self._model.predict_probability(x)
            return Decimal(str(round(float(probs[0]), 4)))
        except Exception:
            logger.exception("meta_label_predict_failed_using_default")
            return _DEFAULT_PROBABILITY

    @staticmethod
    def _extract_features(
        candidate: CandidateSignal, snapshot: DataSnapshot
    ) -> list[float]:
        """Extract the 6 features the MetaLabelModel expects."""
        indicators = snapshot.indicators

        # 1. RSI 14
        rsi = float(indicators.rsi_14) if indicators.rsi_14 is not None else 50.0

        # 2. BB position: (close - bb_lower) / (bb_upper - bb_lower)
        bb_pos = 0.5
        if (
            indicators.bb_upper is not None
            and indicators.bb_lower is not None
            and indicators.bb_upper != indicators.bb_lower
        ):
            close = float(candidate.entry_price)
            bb_pos = (close - float(indicators.bb_lower)) / (
                float(indicators.bb_upper) - float(indicators.bb_lower)
            )

        # 3. MACD histogram
        macd_hist = (
            float(indicators.macd_histogram)
            if indicators.macd_histogram is not None
            else 0.0
        )

        # 4. Hour of day (from snapshot timestamp)
        hour = float(snapshot.timestamp.hour)

        # 5. VRP z-score
        vrp = (
            float(snapshot.cross_asset.vrp_zscore)
            if snapshot.cross_asset.vrp_zscore is not None
            else 0.0
        )

        # 6. Volume delta (last bar vs previous bar)
        vol_delta = 0.0
        bars = snapshot.ohlcv_h4
        if len(bars) >= 2:
            prev_vol = bars[-2].volume
            cur_vol = bars[-1].volume
            if prev_vol > 0:
                vol_delta = (cur_vol - prev_vol) / prev_vol

        return [rsi, bb_pos, macd_hist, hour, vrp, vol_delta]
