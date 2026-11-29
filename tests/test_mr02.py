"""MR-02: the business layer depends on a repository, not on SQLite.

The same rules are run against the in-memory repository, with no database at all.
If these pass, swapping the database only needs a new LibraryRepository class.
"""
import ast
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import Library as library
from repository import InMemoryLibraryRepository, LibraryRepository, SqliteLibraryRepository

NOW = datetime(2026, 11, 1, 10, 0)


@pytest.fixture
def repo():
    store = InMemoryLibraryRepository()
    store.initialise(library.DEMO_MEMBERS, library.DEMO_BOOKS)
    return store


def test_sqlite_repository_implements_the_interface(db):
    assert isinstance(SqliteLibraryRepository(db), LibraryRepository)


def test_search_works_on_another_backend(repo):
    assert repo.search_books("martin") == [
        (1, "Clean Code", "Robert Martin", 3),
        (2, "Refactoring", "Martin Fowler", 1),
    ]


def test_borrow_and_return_without_a_database(repo):
    result = library.borrow_book(repo, "S1", 1, now=NOW)
    assert result == library.BorrowResult(True, due_date=NOW + timedelta(days=14))
    assert repo.available_copies(1) == 2

    late = NOW + timedelta(days=14 + 3, hours=1)
    assert library.return_loan(repo, "S1", 1, now=late) == library.ReturnResult(True, fine=3)
    assert repo.available_copies(1) == 3


@pytest.mark.parametrize(
    "member_id, book_id, error",
    [("NOPE", 1, "Member not found"), ("S1", 99, "Book not found")],
)
def test_borrow_rules_on_another_backend(repo, member_id, book_id, error):
    assert library.borrow_book(repo, member_id, book_id, now=NOW).error == error


def test_last_copy_and_loan_limit_on_another_backend(repo):
    assert library.borrow_book(repo, "S1", 2, now=NOW).success
    assert library.borrow_book(repo, "S2", 2, now=NOW).error == "Book is unavailable"
    assert library.borrow_book(repo, "S1", 1, now=NOW).success
    assert library.borrow_book(repo, "S1", 1, now=NOW).success
    assert library.borrow_book(repo, "S1", 3, now=NOW).error == "Borrowing limit reached"


def test_business_layer_contains_no_sql():
    """Library.py must not run SQL itself; every query goes through the repository."""
    tree = ast.parse(Path(library.__file__).read_text(encoding="utf-8"))
    calls = {
        node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    assert not calls & {"execute", "executemany", "executescript", "cursor"}