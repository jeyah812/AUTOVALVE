"""Errors raised by human damage review and governance enforcement."""


class ReviewGovernanceError(Exception):
    """Base exception for Phase 7B human review and governance failures."""


class ReviewSessionNotFoundError(ReviewGovernanceError):
    """Raised when a requested review session ID does not exist."""


class InvalidReviewDecisionError(ReviewGovernanceError):
    """Raised when a review decision violates schema or workflow rules."""


class UnknownDetectionError(ReviewGovernanceError):
    """Raised when a review decision references an unknown detection ID."""


class UnreviewedDetectionsPendingError(ReviewGovernanceError):
    """Raised when downstream progression is attempted with pending detections."""


class GovernanceViolationError(ReviewGovernanceError):
    """Raised when a cross-tier governance invariant is violated."""
