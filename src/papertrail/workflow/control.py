"""Cooperative local and cross-process cancellation."""

from time import monotonic

from papertrail.contracts import CancelledError


class DeadlineExceeded(Exception):
    """The configured application deadline has elapsed."""


class PersistentCancelToken:
    def __init__(self, store, run_id, local=None, deadline=None):
        self.store = store
        self.run_id = run_id
        self.local = local
        self.deadline = deadline

    def is_cancelled(self):
        return bool((self.local and self.local.is_cancelled()) or
                    self.store.stop_requested(self.run_id))

    def raise_if_cancelled(self):
        if self.is_cancelled():
            raise CancelledError("operation cancelled")
        if self.deadline is not None and monotonic() >= self.deadline:
            raise DeadlineExceeded("application deadline exceeded")
