class StudyError(Exception):
    """A safe bilingual message suitable for display without source data."""


class ProviderFailure(StudyError):
    """Stop the job instead of sending every subsequent chunk to a failing API."""
