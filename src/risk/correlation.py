"""Correlation circuit breaker and PCA concentration analysis (T063).

Monitors rolling pairwise correlations among strategy returns and the
concentration of variance explained by the first principal component.
When either metric exceeds its threshold, position sizes are reduced
to prevent correlated blow-ups.

Reduction rules (defaults):
    pairwise > 0.70      -> multiply by 0.70  (reduce 30%)
    1st PC   > 50%       -> multiply by 0.60  (reduce 40%)
    both triggered       -> multiply factors together (0.42)
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import structlog

log = structlog.get_logger("apex.risk")


class CorrelationBreaker:
    """Rolling correlation and PCA-based position reduction.

    Parameters
    ----------
    window:
        Look-back window in trading days for rolling calculations.
    pairwise_threshold:
        Pearson correlation threshold above which pairwise reduction
        is triggered.
    pca_threshold:
        Variance-explained ratio for the 1st principal component above
        which PCA reduction is triggered.
    pairwise_reduction:
        Fraction to *reduce* when pairwise threshold is breached.
        A value of 0.30 means position is multiplied by 0.70.
    pca_reduction:
        Fraction to *reduce* when PCA threshold is breached.
        A value of 0.40 means position is multiplied by 0.60.
    """

    def __init__(
        self,
        window: int = 21,
        pairwise_threshold: float = 0.70,
        pca_threshold: float = 0.50,
        pairwise_reduction: float = 0.30,
        pca_reduction: float = 0.40,
    ) -> None:
        self.window = window
        self.pairwise_threshold = pairwise_threshold
        self.pca_threshold = pca_threshold
        self.pairwise_reduction = pairwise_reduction
        self.pca_reduction = pca_reduction

    # ------------------------------------------------------------------
    # Pairwise correlation
    # ------------------------------------------------------------------

    def calculate_pairwise(
        self, returns: dict[str, list[float]]
    ) -> dict[tuple[str, str], float]:
        """Calculate rolling pairwise Pearson correlations.

        Parameters
        ----------
        returns:
            Mapping of ``strategy_id`` to a list of daily returns.  Only
            the most recent ``self.window`` observations are used.

        Returns
        -------
        dict:
            Keys are ``(strategy_a, strategy_b)`` pairs (unordered),
            values are correlation coefficients in ``[-1, 1]``.
        """
        strategy_ids = sorted(returns.keys())
        if len(strategy_ids) < 2:
            return {}

        # Build a (window x n_strategies) array, trimming to window.
        arrays: dict[str, np.ndarray] = {}
        for sid in strategy_ids:
            arr = np.array(returns[sid], dtype=np.float64)
            arrays[sid] = arr[-self.window:]

        # Ensure all arrays have the same length (trim to the shortest).
        min_len = min(len(a) for a in arrays.values())
        if min_len < 3:
            # Not enough data for a meaningful correlation.
            return {}

        for sid in arrays:
            arrays[sid] = arrays[sid][-min_len:]

        correlations: dict[tuple[str, str], float] = {}
        for i, sid_a in enumerate(strategy_ids):
            for sid_b in strategy_ids[i + 1:]:
                corr = float(np.corrcoef(arrays[sid_a], arrays[sid_b])[0, 1])
                # Guard against NaN from zero-variance series.
                if np.isnan(corr):
                    corr = 0.0
                correlations[(sid_a, sid_b)] = corr

        return correlations

    # ------------------------------------------------------------------
    # PCA concentration
    # ------------------------------------------------------------------

    def calculate_pca_concentration(
        self, returns: dict[str, list[float]]
    ) -> float:
        """Calculate the variance ratio of the 1st principal component.

        Uses eigenvalue decomposition of the covariance matrix
        (no sklearn dependency required).

        Returns
        -------
        float:
            Fraction of total variance explained by the 1st PC, in [0, 1].
            Returns 0.0 if there is insufficient data.
        """
        strategy_ids = sorted(returns.keys())
        if len(strategy_ids) < 2:
            return 0.0

        # Build matrix: each column is a strategy's return series.
        arrays = []
        for sid in strategy_ids:
            arr = np.array(returns[sid], dtype=np.float64)
            arrays.append(arr[-self.window:])

        min_len = min(len(a) for a in arrays)
        if min_len < 3:
            return 0.0

        matrix = np.column_stack([a[-min_len:] for a in arrays])

        # Centre columns (subtract mean).
        matrix = matrix - matrix.mean(axis=0)

        # Covariance matrix.
        cov = np.cov(matrix, rowvar=False)

        # Eigenvalue decomposition.
        eigenvalues = np.linalg.eigvalsh(cov)

        total_var = eigenvalues.sum()
        if total_var <= 0:
            return 0.0

        # eigvalsh returns eigenvalues in ascending order; the largest is last.
        first_pc_ratio = float(eigenvalues[-1] / total_var)
        return first_pc_ratio

    # ------------------------------------------------------------------
    # Combined reduction factor
    # ------------------------------------------------------------------

    def get_reduction_factor(
        self, returns: dict[str, list[float]]
    ) -> Decimal:
        """Get total multiplicative reduction factor.

        The factor is the product of:
        * ``1 - pairwise_reduction`` if any pairwise correlation exceeds
          the threshold.
        * ``1 - pca_reduction`` if the 1st PC variance ratio exceeds
          the threshold.

        Examples (defaults):
            neither triggered   -> 1.00
            pairwise only       -> 0.70
            PCA only            -> 0.60
            both triggered      -> 0.42
        """
        factor = Decimal("1")

        # --- Pairwise check ---
        pairwise = self.calculate_pairwise(returns)
        pairwise_breach = False
        breaching_pairs: list[tuple[str, str]] = []
        for pair, corr in pairwise.items():
            if corr > self.pairwise_threshold:
                pairwise_breach = True
                breaching_pairs.append(pair)

        if pairwise_breach:
            reduction = Decimal("1") - Decimal(str(self.pairwise_reduction))
            factor *= reduction
            log.warning(
                "correlation_pairwise_breach",
                breaching_pairs=[f"{a}-{b}" for a, b in breaching_pairs],
                reduction_factor=str(reduction),
            )

        # --- PCA check ---
        pca_ratio = self.calculate_pca_concentration(returns)
        if pca_ratio > self.pca_threshold:
            reduction = Decimal("1") - Decimal(str(self.pca_reduction))
            factor *= reduction
            log.warning(
                "correlation_pca_breach",
                first_pc_ratio=f"{pca_ratio:.4f}",
                threshold=str(self.pca_threshold),
                reduction_factor=str(reduction),
            )

        if factor < Decimal("1"):
            log.warning(
                "correlation_total_reduction",
                combined_factor=str(factor),
            )

        return factor
