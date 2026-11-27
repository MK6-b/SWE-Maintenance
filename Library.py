import sqlite3
from dataclasses import dataclass
from typing import Optional
from datetime import datetime, timedelta
DB = "library.db"

# --- Business rules (requirements 2, 4, 5) ---
MAX_ACTIVE_LOANS = 3
LOAN_PERIOD_DAYS = 14
FINE_PER_DAY_LATE = 1

# --- Stored codes ---
STATUS_ACTIVE = "ACTIVE"
BOOK_UNAVAILABLE = 0
BOOK_AVAILABLE = 1
LOAN_OPEN = 0
LOAN_RETURNED = 1

# --- Menu choices ---
MENU_SEARCH = "1"
MENU_BORROW = "2"
MENU_RETURN = "3"
MENU_EXIT = "4"


def setup():
    db = sqlite3.connect(DB)
    c = db.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS members(
            id TEXT PRIMARY KEY,
            name TEXT,
            status TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS books(
            id INTEGER PRIMARY KEY,
            title TEXT,
            author TEXT,
            available INTEGER
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS loans(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id TEXT,
            book_id INTEGER,
            borrow_date TEXT,
            due_date TEXT,
            returned INTEGER
        )
    """)

    db.commit()

    c.execute(
        "INSERT OR IGNORE INTO members VALUES ('S1','Ali','ACTIVE')"
    )

    c.execute(
        "INSERT OR IGNORE INTO members VALUES ('S2','Sara','ACTIVE')"
    )

    c.execute(
        "INSERT OR IGNORE INTO books VALUES (1,'Clean Code','Robert Martin',1)"
    )

    c.execute(
        "INSERT OR IGNORE INTO books VALUES (2,'Refactoring','Martin Fowler',1)"
    )

    c.execute(
        "INSERT OR IGNORE INTO books VALUES (3,'Design Patterns','Gamma et al.',1)"
    )

    db.commit()
    return db


# ======================================================================
# Business logic layer: no print() or input() below this point
# ======================================================================

@dataclass
class BorrowResult:
    success: bool
    error: Optional[str] = None
    due_date: Optional[datetime] = None


@dataclass
class ReturnResult:
    success: bool
    error: Optional[str] = None
    fine: int = 0


def find_books(db, text):
    c = db.cursor()
    c.execute(
        """SELECT id,title,author,available
           FROM books
           WHERE title LIKE ? OR author LIKE ?""",
        ("%" + text + "%", "%" + text + "%")
    )
    return c.fetchall()


def find_member(c, member_id):
    c.execute(
        "SELECT id,status FROM members WHERE id=?",
        (member_id,)
    )
    return c.fetchone()


def find_book(c, book_id):
    c.execute(
        "SELECT available FROM books WHERE id=?",
        (book_id,)
    )
    return c.fetchone()


def count_active_loans(c, member_id):
    c.execute(
        """SELECT COUNT(*) FROM loans
           WHERE member_id=? AND returned=?""",
        (member_id, LOAN_OPEN)
    )
    return c.fetchone()[0]


def check_borrow_rules(c, member_id, book_id):
    """Return the reason the loan is refused, or None if it is allowed.

    Rules are checked in the original order; the first failure wins.
    """
    member = find_member(c, member_id)
    if not member:
        return "Member not found"
    if member[1] != STATUS_ACTIVE:
        return "Member is not active"

    book = find_book(c, book_id)
    if not book:
        return "Book not found"
    if book[0] == BOOK_UNAVAILABLE:
        return "Book is unavailable"

    if count_active_loans(c, member_id) >= MAX_ACTIVE_LOANS:
        return "Borrowing limit reached"

    return None


def calculate_due_date(borrow_date):
    return borrow_date + timedelta(days=LOAN_PERIOD_DAYS)


def create_loan(c, member_id, book_id, borrow_date, due_date):
    c.execute(
        """INSERT INTO loans
           (member_id,book_id,borrow_date,due_date,returned)
           VALUES(?,?,?,?,?)""",
        (
            member_id,
            book_id,
            borrow_date.isoformat(),
            due_date.isoformat(),
            LOAN_OPEN
        )
    )
    c.execute(
        "UPDATE books SET available=? WHERE id=?",
        (BOOK_UNAVAILABLE, book_id)
    )


def borrow_book(db, member_id, book_id, now=None):
    """Lend a book if all rules allow it. Returns a BorrowResult."""
    c = db.cursor()

    error = check_borrow_rules(c, member_id, book_id)
    if error:
        return BorrowResult(False, error=error)

    today = now or datetime.now()
    due = calculate_due_date(today)
    create_loan(c, member_id, book_id, today, due)
    db.commit()

    return BorrowResult(True, due_date=due)


def find_open_loan(c, member_id, book_id):
    c.execute(
        """SELECT id,due_date FROM loans
           WHERE member_id=? AND book_id=? AND returned=?""",
        (member_id, book_id, LOAN_OPEN)
    )
    return c.fetchone()


def calculate_fine(due_date, return_date):
    late = (return_date - due_date).days
    return late * FINE_PER_DAY_LATE if late > 0 else 0


def close_loan(c, loan_id, book_id):
    c.execute(
        "UPDATE loans SET returned=? WHERE id=?",
        (LOAN_RETURNED, loan_id)
    )
    c.execute(
        "UPDATE books SET available=? WHERE id=?",
        (BOOK_AVAILABLE, book_id)
    )


def return_loan(db, member_id, book_id, now=None):
    """Close an open loan and work out the fine. Returns a ReturnResult."""
    c = db.cursor()

    loan = find_open_loan(c, member_id, book_id)
    if not loan:
        return ReturnResult(False, error="Active loan not found")

    loan_id, due_text = loan
    fine = calculate_fine(datetime.fromisoformat(due_text), now or datetime.now())
    close_loan(c, loan_id, book_id)
    db.commit()

    return ReturnResult(True, fine=fine)


# ======================================================================
# User interface layer: console input/output only, delegates to the above
# ======================================================================

def search_books(db, text):
    rows = find_books(db, text)

    for row in rows:
        print(row[0], row[1], "-", row[2],
              "Available:", bool(row[3]))

    return rows


def borrow(db, member_id, book_id):
    result = borrow_book(db, member_id, book_id)

    if not result.success:
        print(result.error)
        return False

    print("Book borrowed. Due:", result.due_date.date())
    return True


def return_book(db, member_id, book_id):
    result = return_loan(db, member_id, book_id)

    if not result.success:
        print(result.error)
        return False

    print("Book returned")
    if result.fine:
        print("Fine:", result.fine)
    return True


def print_menu():
    print("\nLIBRARY")
    print("1 Search")
    print("2 Borrow")
    print("3 Return")
    print("4 Exit")


def ask_member_and_book():
    member = input("Member ID: ")
    book = int(input("Book ID: "))
    return member, book


def main():
    db = setup()
    while True:
        print_menu()
        choice = input("Choice: ")

        if choice == MENU_SEARCH:
            text = input("Search: ")
            search_books(db, text)

        elif choice == MENU_BORROW:
            borrow(db, *ask_member_and_book())

        elif choice == MENU_RETURN:
            return_book(db, *ask_member_and_book())

        elif choice == MENU_EXIT:
            db.close()
            break

        else:
            print("Invalid choice")


if name == "main":
    main()
    