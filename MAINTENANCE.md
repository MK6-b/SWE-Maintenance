# Phase 2 maintenance

- MR-01 adds multiple copies per title. Availability is calculated from `total_copies` and open loans. The migration preserves existing book IDs and loans.
- Corrective maintenance handles non-numeric Book IDs during borrowing and returning and returns the user to the menu.
- MR-02 is documented in the project report as a proposed database replacement. This snapshot uses SQLite.

Run the maintenance tests from the repository root with `python -m unittest discover -s tests -v`. All 8 tests passed for this snapshot.
