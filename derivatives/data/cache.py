"""Extend datasets cache registry with derivatives-only types."""

from __future__ import annotations

from datasets.data import cache as _datasets_cache
from datasets.data.cache import CachedDataSource

from derivatives.data.types import OptionChain, OptionQuote, RiskFreeRate

_datasets_cache._REGISTRY.update(
    {
        "OptionChain": OptionChain,
        "OptionQuote": OptionQuote,
        "RiskFreeRate": RiskFreeRate,
    }
)

__all__ = ["CachedDataSource"]
