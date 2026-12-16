"""Szyfrowane połączenie z serwerem Apple, który podpisuje obraz deweloperski dla konkretnego telefonu.

pymobiledevice3 wysyła tam identyfikator telefonu zwykłym HTTP i bez sprawdzania certyfikatu.
Serwer obsługuje HTTPS, ale jego certyfikat wystawia Apple Root CA, którego Windows nie zna.
"""

from __future__ import annotations

from pathlib import Path

import requests
from pymobiledevice3.restore import tss

ADDRESS = "https://gs.apple.com/TSS/controller?action=2"
ROOT_CERTIFICATE = Path(__file__).with_name("apple-root-ca.pem")


class _VerifiedRequests:
    """Podstawiane w module `tss` zamiast `requests`."""

    @staticmethod
    def post(url: str, **options) -> requests.Response:
        return requests.post(url, **options | {"verify": str(ROOT_CERTIFICATE), "timeout": 30})


def secure() -> None:
    tss.TSS_CONTROLLER_ACTION_URL = ADDRESS
    tss.requests = _VerifiedRequests
