"""حزمة الاستخلاص — أرقام المستخدم من كلامه، مُقيَّدة باقتباساتها."""
from intake.extract import (
    Candidate,
    UnverifiedNumber,
    extract,
    extract_verified,
    iter_candidates,
    normalize,
    verify,
)

__all__ = [
    "Candidate",
    "UnverifiedNumber",
    "extract",
    "extract_verified",
    "iter_candidates",
    "normalize",
    "verify",
]
