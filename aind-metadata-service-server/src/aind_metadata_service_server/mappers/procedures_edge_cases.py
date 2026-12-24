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
    # Also in NSB Present: identical, or differing only by the "Sx-NN "
    # prefix on the Procedure option
    "NSB2023": {
        "697582",
        "709327",
        "709950",
        "710125",
        "710196",
        "713524",
        "713667",
        "715606",
        "715607",
        "716436",
        "717377",
        "717487",
        "758520",
        "758901",
        "758905",
        "760331",
        "767538",
        "769907",
        "769938",
        "776263",
        "779248",
        "781332",
        "781333",
    },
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
