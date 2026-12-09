import re
from sqlalchemy.orm import Session


def next_sequence(db: Session, column, prefix: str) -> int:
    """Next numeric suffix for codes shaped like '<prefix><NNN>'.

    Based on the highest existing suffix (not on a row count) so codes stay unique even after
    pending rows were deleted and regenerated.
    """
    highest = 0
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for (code,) in db.query(column).filter(column.like(f"{prefix}%")).all():
        match = pattern.match(code or "")
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1
