class UserError(Exception):
    """The request can't be done as asked (bad range, no speech, etc.). Maps to HTTP 400."""


class MediaError(Exception):
    """FFmpeg / media processing failed. Maps to HTTP 500 with a generic message."""


class ProviderError(Exception):
    """The generative video provider failed or timed out."""
