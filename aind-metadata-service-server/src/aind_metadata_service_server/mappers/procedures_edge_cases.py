"""Stop-gap fixes for known data problems in the procedures sources.

Remove an entry once the data owners fix the problem at the source.
"""

import logging
from typing import List

# Surgeries entered in two NSB lists. The rows in these older lists are
# skipped, and the copy in the newer list is kept.
DUPLICATE_NSB_SUBJECTS = {
    # Also in NSB 2023, which has the burr angle as well
    "NSB2019": {"661790", "661792", "661793"},
    # Identical rows are also in NSB Present
    "NSB2023": {"758901", "758905"},
}


def skip_duplicate_nsb_rows(source: str, subject_id: str, rows: List) -> List:
    """
    Drop a subject's rows from an NSB list when they duplicate another list.

    Parameters
    ----------
    source : str
      Key in DUPLICATE_NSB_SUBJECTS, e.g. "NSB2019"
    subject_id : str
      The subject the rows were requested for
    rows : List
      The subject's rows from that list

    Returns
    -------
    List
      An empty list if the subject's rows are duplicates, else rows

    """
    if rows and subject_id in DUPLICATE_NSB_SUBJECTS.get(source, set()):
        logging.info(f"Skipping duplicate {source} rows for {subject_id}")
        return []
    return rows
