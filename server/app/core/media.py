from app.core.config import settings


def media_url(path: str) -> str:
    """A stored media path (listening/x.mp3, avatars/…) as a URL under MEDIA_BASE_URL; full URLs are left alone."""
    if path.startswith(("http://", "https://")):
        return path
    return f"{settings.media_base_url.rstrip('/')}/{path.lstrip('/')}"
