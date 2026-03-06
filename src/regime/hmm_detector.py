"""Secondary regime detector using Online HMM -- Cappe 2009 (T039).

Implements an online Expectation-Maximisation (EM) algorithm for a
two-state Gaussian Hidden Markov Model.  Initial parameters are estimated
from a batch of 252 trading days using hmmlearn, then updated online with
a decaying step size to avoid full-history refits (prevents look-ahead bias).

State mapping:
    - State 0: calm / low-volatility
    - State 1: turbulent / high-volatility
"""

from __future__ import annotations

import numpy as np
import structlog
from hmmlearn.hmm import GaussianHMM

logger = structlog.get_logger("apex.data.regime")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_STATE_CALM: int = 0
_STATE_TURBULENT: int = 1
_N_FEATURES: int = 2  # (log_return, realized_volatility)


class OnlineHMMDetector:
    """Online HMM regime detector (Cappe 2009 online EM).

    Parameters
    ----------
    n_states:
        Number of hidden states (default 2: calm, turbulent).
    alpha:
        Step-size decay exponent.  The learning rate at step *t* is
        ``eta_t = 1 / t^alpha``.  Default 0.6 balances adaptability
        and stability.
    """

    def __init__(self, n_states: int = 2, alpha: float = 0.6) -> None:
        self.n_states = n_states
        self.alpha = alpha

        # HMM parameters (populated by initialize)
        self._transition: np.ndarray | None = None  # (n_states, n_states)
        self._means: np.ndarray | None = None  # (n_states, n_features)
        self._covars: np.ndarray | None = None  # (n_states, n_features, n_features)
        self._startprob: np.ndarray | None = None  # (n_states,)

        # Online EM sufficient statistics
        self._gamma: np.ndarray | None = None  # current state posterior
        self._t: int = 0  # step counter

        # Normalisation statistics (fitted on init batch)
        self._mean_features: np.ndarray | None = None  # (n_features,)
        self._std_features: np.ndarray | None = None  # (n_features,)

        # Current state tracking
        self._current_state: int = _STATE_CALM
        self._current_prob: float = 0.5

        self._initialized: bool = False

    # ------------------------------------------------------------------
    # Initialization (batch)
    # ------------------------------------------------------------------

    def initialize(
        self,
        returns: np.ndarray,
        volatility: np.ndarray,
    ) -> None:
        """Initialize HMM parameters from a batch of historical data.

        Fits a ``GaussianHMM`` on 252 trading days to obtain initial
        transition matrix, means, and covariances.

        Parameters
        ----------
        returns:
            Array of daily log returns (length >= 252).
        volatility:
            Array of 21-day realized volatility values (same length as
            *returns*).

        Raises
        ------
        ValueError
            If input arrays have different lengths or are too short.
        """
        if len(returns) != len(volatility):
            raise ValueError(
                f"returns and volatility must have same length, "
                f"got {len(returns)} and {len(volatility)}"
            )
        if len(returns) < 252:
            raise ValueError(
                f"Need at least 252 data points for initialization, "
                f"got {len(returns)}"
            )

        # Use the last 252 points for fitting
        features = np.column_stack([returns[-252:], volatility[-252:]])

        # Compute normalisation statistics from the batch
        self._mean_features = features.mean(axis=0)
        self._std_features = features.std(axis=0)
        # Guard against zero std
        self._std_features[self._std_features == 0] = 1.0

        # Normalise features
        features_norm = (features - self._mean_features) / self._std_features

        # Fit batch HMM with fixed random state for determinism
        model = GaussianHMM(
            n_components=self.n_states,
            covariance_type="full",
            n_iter=100,
            random_state=42,
            tol=1e-4,
        )
        model.fit(features_norm)

        # Extract parameters
        self._transition = model.transmat_.copy()
        self._means = model.means_.copy()
        self._covars = model.covars_.copy()
        self._startprob = model.startprob_.copy()

        # Ensure state 0 = calm (lower volatility mean),
        # state 1 = turbulent (higher volatility mean).
        # Volatility is the second feature (index 1).
        if self._means[0, 1] > self._means[1, 1]:
            self._swap_states()

        # Initialise online EM state
        # Compute initial posterior from the last observation
        last_obs = features_norm[-1:]
        log_posteriors = model.score_samples(last_obs)[1]
        self._gamma = np.exp(log_posteriors[0])
        self._gamma /= self._gamma.sum()

        self._current_state = int(np.argmax(self._gamma))
        self._current_prob = float(self._gamma[self._current_state])

        self._t = 1
        self._initialized = True

        logger.info(
            "hmm_initialized",
            n_states=self.n_states,
            alpha=self.alpha,
            batch_size=252,
            initial_state=self._current_state,
            initial_prob=round(self._current_prob, 4),
            means=self._means.tolist(),
        )

    # ------------------------------------------------------------------
    # Online EM update
    # ------------------------------------------------------------------

    def update(
        self,
        return_: float,
        volatility: float,
    ) -> tuple[int, float]:
        """Perform an online EM update with a single new observation.

        Implements the Cappe (2009) online EM approach: update sufficient
        statistics with a decaying learning rate ``eta_t = 1/t^alpha``,
        then recompute the state posterior.

        Parameters
        ----------
        return_:
            Daily log return for the current period.
        volatility:
            21-day realized volatility for the current period.

        Returns
        -------
        tuple[int, float]
            ``(state, probability)`` where state is 0 (calm) or
            1 (turbulent) and probability is the posterior probability
            of the assigned state.

        Raises
        ------
        RuntimeError
            If :meth:`initialize` has not been called.
        """
        if not self._initialized:
            raise RuntimeError(
                "OnlineHMMDetector must be initialized before calling update(). "
                "Call initialize() first."
            )

        self._t += 1

        # Normalise the observation
        obs = np.array([return_, volatility])
        obs_norm = (obs - self._mean_features) / self._std_features

        # Step-size decay (Cappe 2009)
        eta = 1.0 / (self._t ** self.alpha)

        # E-step: compute predicted state distribution
        # predicted = gamma_{t-1} @ transition
        predicted = self._gamma @ self._transition  # (n_states,)

        # Compute emission probabilities for each state
        emission_probs = np.zeros(self.n_states)
        for s in range(self.n_states):
            emission_probs[s] = self._gaussian_pdf(
                obs_norm, self._means[s], self._covars[s]
            )

        # Posterior: gamma_t proportional to predicted * emission
        gamma_new = predicted * emission_probs
        gamma_sum = gamma_new.sum()
        if gamma_sum > 0:
            gamma_new /= gamma_sum
        else:
            # Fallback: uniform
            gamma_new = np.ones(self.n_states) / self.n_states

        # M-step: update sufficient statistics with step size eta
        for s in range(self.n_states):
            weight = gamma_new[s]
            if weight < 1e-10:
                continue

            # Update means
            self._means[s] = (
                (1.0 - eta) * self._means[s]
                + eta * weight * obs_norm
            )

            # Update covariances
            diff = obs_norm - self._means[s]
            outer = np.outer(diff, diff)
            self._covars[s] = (
                (1.0 - eta) * self._covars[s]
                + eta * weight * outer
            )

            # Ensure covariance remains positive definite
            self._covars[s] = self._regularise_covariance(self._covars[s])

        # Update transition matrix rows (Cappe 2009 Section 3)
        for s in range(self.n_states):
            if self._gamma[s] > 1e-10:
                # Numerator: joint probability of being in state s at t-1
                # and transitioning to each state at t
                xi_s = self._gamma[s] * self._transition[s] * emission_probs
                xi_sum = xi_s.sum()
                if xi_sum > 0:
                    xi_s /= xi_sum
                    self._transition[s] = (
                        (1.0 - eta) * self._transition[s] + eta * xi_s
                    )
                    # Re-normalise row
                    row_sum = self._transition[s].sum()
                    if row_sum > 0:
                        self._transition[s] /= row_sum

        # Store new posterior
        self._gamma = gamma_new.copy()
        self._current_state = int(np.argmax(self._gamma))
        self._current_prob = float(self._gamma[self._current_state])

        logger.debug(
            "hmm_updated",
            t=self._t,
            eta=round(eta, 6),
            state=self._current_state,
            probability=round(self._current_prob, 4),
            gamma=self._gamma.tolist(),
        )

        return self._current_state, self._current_prob

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    def get_state(self) -> tuple[int, float]:
        """Return the current state and its posterior probability.

        Returns
        -------
        tuple[int, float]
            ``(state, probability)``.

        Raises
        ------
        RuntimeError
            If the detector has not been initialized.
        """
        if not self._initialized:
            raise RuntimeError(
                "OnlineHMMDetector must be initialized before calling "
                "get_state(). Call initialize() first."
            )
        return self._current_state, self._current_prob

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _swap_states(self) -> None:
        """Swap state labels so that state 0 has lower volatility mean."""
        self._means = self._means[::-1].copy()
        self._covars = self._covars[::-1].copy()
        self._transition = self._transition[::-1, ::-1].copy()
        self._startprob = self._startprob[::-1].copy()

    @staticmethod
    def _gaussian_pdf(
        x: np.ndarray,
        mean: np.ndarray,
        cov: np.ndarray,
    ) -> float:
        """Compute multivariate Gaussian PDF at *x*.

        Parameters
        ----------
        x:
            Observation vector (n_features,).
        mean:
            Mean vector (n_features,).
        cov:
            Covariance matrix (n_features, n_features).

        Returns
        -------
        float
            Probability density at *x*.
        """
        k = len(x)
        diff = x - mean

        det = np.linalg.det(cov)
        if det <= 0:
            # Fallback for degenerate covariance
            det = 1e-10

        inv_cov = np.linalg.inv(cov)
        exponent = -0.5 * diff @ inv_cov @ diff
        norm_const = np.sqrt((2.0 * np.pi) ** k * det)
        return float(np.exp(exponent) / norm_const)

    @staticmethod
    def _regularise_covariance(
        cov: np.ndarray,
        min_var: float = 1e-4,
    ) -> np.ndarray:
        """Ensure covariance matrix remains positive definite.

        Adds a small ridge to the diagonal if eigenvalues are too small.

        Parameters
        ----------
        cov:
            Covariance matrix (n_features, n_features).
        min_var:
            Minimum allowed eigenvalue (default 1e-4).

        Returns
        -------
        np.ndarray
            Regularised covariance matrix.
        """
        eigenvalues = np.linalg.eigvalsh(cov)
        if eigenvalues.min() < min_var:
            cov = cov + np.eye(cov.shape[0]) * (min_var - eigenvalues.min())
        return cov
