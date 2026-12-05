import logging
from json import dumps
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


MAX_PHOTO_BYTES = 4 * 1024 * 1024
logger = logging.getLogger(__name__)


class PhotoStorageError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def storage_request(method, *, key=None, body=None, content_type=None):
    if not settings.SUPABASE_STORAGE_URL:
        raise PhotoStorageError
    base = urlsplit(settings.SUPABASE_STORAGE_URL)
    if (base.scheme != "https" or not base.hostname or base.username or base.password
            or base.path not in ("", "/") or base.query or base.fragment):
        raise ImproperlyConfigured("SUPABASE_STORAGE_URL musi być adresem HTTPS projektu Supabase.")
    bucket = quote(settings.SUPABASE_STORAGE_BUCKET, safe="")
    authenticated = "authenticated/" if method == "GET" else ""
    url = f"{base.geturl().rstrip('/')}/storage/v1/object/{authenticated}{bucket}"
    if key is not None:
        url += f"/{quote(key, safe='/')}"
    headers = {"apikey": settings.SUPABASE_STORAGE_SECRET_KEY}
    if content_type:
        headers["Content-Type"] = content_type
    if method == "POST":
        headers["x-upsert"] = "false"
    request = Request(url, method=method, headers=headers, data=body)
    try:
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            if method == "GET":
                image = response.read(MAX_PHOTO_BYTES + 1)
                if not image or len(image) > MAX_PHOTO_BYTES:
                    raise PhotoStorageError
                return image
    except HTTPError as error:
        error.close()
        raise PhotoStorageError from None
    except OSError:
        raise PhotoStorageError from None


def stage_photo(inspection_id, content):
    if not settings.SUPABASE_STORAGE_URL:
        return {"image": content, "storage_key": None}
    key = f"inspections/{inspection_id}/{uuid4().hex}.jpg"
    storage_request("POST", key=key, body=content, content_type="image/jpeg")
    return {"image": None, "storage_key": key}


def read_photo(photo):
    if photo.storage_key is None:
        return bytes(photo.image)
    return storage_request("GET", key=photo.storage_key)


def remove_photos(keys):
    if not keys:
        return
    try:
        storage_request("DELETE", body=dumps({"prefixes": keys}).encode(), content_type="application/json")
    except (PhotoStorageError, ImproperlyConfigured):
        logger.warning("Nie udało się usunąć plików z magazynu zdjęć. Wymagane sprzątanie magazynu.")
