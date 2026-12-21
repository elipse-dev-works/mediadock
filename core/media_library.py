"""Read tags and embedded cover art from locally downloaded audio files."""

import base64

from mutagen import File
from mutagen.flac import Picture
from mutagen.id3 import ID3
from mutagen.mp4 import MP4
from mutagen.oggopus import OggOpus


def _first(tags, key):
    value = tags.get(key, []) if tags else []
    return str(value[0]) if value else ""


def audio_metadata(path):
    audio = File(path, easy=True)
    if audio is None:
        return {"title": "", "artist": "", "album": "", "duration": None, "has_cover": False}
    tags = audio.tags
    return {"title": _first(tags, "title"), "artist": _first(tags, "artist"),
            "album": _first(tags, "album"),
            "duration": round(audio.info.length) if audio.info and getattr(audio.info, "length", None) else None,
            "has_cover": embedded_cover(path) is not None}


def embedded_cover(path):
    audio = File(path)
    if audio is None or not audio.tags:
        return None
    data = None
    if isinstance(audio.tags, ID3):
        pictures = audio.tags.getall("APIC")
        if pictures:
            data = pictures[0].data
    elif isinstance(audio, MP4):
        covers = audio.tags.get("covr", [])
        if covers:
            data = bytes(covers[0])
    elif isinstance(audio, OggOpus):
        pictures = audio.tags.get("metadata_block_picture", [])
        if pictures:
            data = Picture(base64.b64decode(pictures[0])).data
    elif getattr(audio, "pictures", None):
        data = audio.pictures[0].data
    if not data or len(data) > 5_000_000:
        return None
    if data.startswith(b"\xff\xd8\xff"):
        return data, "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return data, "image/png"
    return None
