"""Custom exception types.

Having our own exception classes lets each layer say *what* went wrong
(no network, search engine refused, nothing found) so the chat layer can
give the user a clear, friendly message instead of a crash.
"""


class PegasusError(Exception):
    """Base class for every error PEGASUS raises on purpose."""


class NetworkError(PegasusError):
    """The internet could not be reached (offline, DNS failure, timeout)."""


class SearchError(PegasusError):
    """A search provider failed for a reason other than the network."""


class RateLimitError(SearchError):
    """A search provider asked us to slow down."""


class FetchError(PegasusError):
    """A single web page could not be downloaded or read."""
