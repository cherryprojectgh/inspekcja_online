import re
from hashlib import sha256

from django.utils.crypto import salted_hmac


def inspection_token(seed):
    return salted_hmac("inspection-link", seed, algorithm="sha256").hexdigest()


def token_digest(token):
    return sha256(token.encode("ascii")).hexdigest()


def authorization_digest(header):
    match = re.fullmatch(r"Bearer ([a-f0-9]{64})", header)
    return token_digest(match[1]) if match else None
