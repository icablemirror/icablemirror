"""Zastępuje pytun_pmd3 w gotowym programie.

Oryginał przy samym imporcie ładuje wintun.dll ze sterownikiem sieciowym Windows. iCableMirror łączy się
z telefonem tunelem w przestrzeni użytkownika, więc sterownika nie potrzebuje i go nie rozprowadza.
"""


class TunTapDevice:
    def __init__(self, *_: object) -> None:
        raise RuntimeError("Ten program nie zawiera sterownika sieciowego. Użyj tunelu --userspace.")
