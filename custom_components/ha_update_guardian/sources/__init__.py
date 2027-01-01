"""Release notes, Matter DCL, and community feedback fetchers."""

from .aggregator import collect_update_evidence
from .models import FeedbackItem, UpdateEvidence, is_changelog_sparse

__all__ = ["FeedbackItem", "UpdateEvidence", "collect_update_evidence", "is_changelog_sparse"]
