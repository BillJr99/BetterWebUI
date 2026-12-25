"""Review H1: a name that RESOLVES to loopback must NOT be allowed.

The old host_allowed() called getaddrinfo, so an attacker-controlled record answering
127.0.0.1 passed the gate. That is DNS rebinding, the thing the gate exists to stop.
Run: python3 -B probe-host.py   (expect WRONG once)
"""
import sys

sys.path.insert(0, ".")
from services.service_key import host_allowed  # noqa: E402

CASES = [
    ("127.0.0.1", True),
    ("::1", True),
    ("localhost", True),
    ("foo.localhost", True),
    ("attacker.example", False),
    ("example.com", False),
    ("", False),
]

bad = []
for host, want in CASES:
    got = host_allowed(host)
    flag = "ok " if got == want else "BAD"
    print(f"{flag} host_allowed({host!r}) = {got} (want {want})")
    if got != want:
        bad.append((host, got, want))

print()
if bad:
    print("WRONG:", bad)
    sys.exit(1)
print("all cases right")
