"""Errors raised on purpose: every one stops the run instead of hiding a problem."""


class FinopsError(Exception):
    """Base class for all deliberate failures."""


class ValidationError(FinopsError):
    """An input record or configuration value is malformed."""


class IngestConflictError(FinopsError):
    """A source ID was seen again with different content. Raw records never change."""


class CurrencyMismatchError(FinopsError):
    """Money in more than one currency met in one calculation."""


class PriceCardError(FinopsError):
    """The price card is inconsistent (overlapping effective periods)."""


class ReconciliationFailedError(FinopsError):
    """Reconciliation is out of tolerance or incomplete."""


class StaleStoreError(FinopsError):
    """The DuckDB file was filled from different inputs. Use a fresh file."""
