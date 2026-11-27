import sqlite3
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
def search_books(db, text):
    c = db.cursor()
    c.execute(
        """SELECT id,title,author,available
           FROM books
           WHERE title LIKE ? OR author LIKE ?""",
        ("%" + text + "%", "%" + text + "%")
    )

    rows = c.fetchall()

    for row in rows:
        print(row[0], row[1], "-", row[2],
              "Available:", bool(row[3]))

    return rows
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


def borrow(db, member_id, book_id):
    c = db.cursor()

    error = check_borrow_rules(c, member_id, book_id)
    if error:
        print(error)
        return False

    today = datetime.now()
    due = calculate_due_date(today)
    create_loan(c, member_id, book_id, today, due)
    db.commit()

    print("Book borrowed. Due:", due.date())
    return True

def return_book(db, member_id, book_id):
    c = db.cursor()
    c.execute(
        """SELECT id,due_date FROM loans
           WHERE member_id=? AND book_id=? AND returned=?""",
        (member_id, book_id, LOAN_OPEN)
    )

    loan = c.fetchone()

    if not loan:
        print("Active loan not found")
        return False

    loan_id = loan[0]
    due = datetime.fromisoformat(loan[1])
    today = datetime.now()

    late = (today - due).days
    fine = late * FINE_PER_DAY_LATE if late > 0 else 0

    c.execute(
        "UPDATE loans SET returned=? WHERE id=?",
        (LOAN_RETURNED, loan_id)
    )

    c.execute(
        "UPDATE books SET available=? WHERE id=?",
        (BOOK_AVAILABLE, book_id)
    )

    db.commit()

    print("Book returned")

    if fine:
        print("Fine:", fine)

    return True
def main():
    db = setup()
    while True:
        print("\nLIBRARY")
        print("1 Search")
        print("2 Borrow")
        print("3 Return")
        print("4 Exit")

        choice = input("Choice: ")

        if choice == MENU_SEARCH:
            text = input("Search: ")
            search_books(db, text)

        elif choice == MENU_BORROW:
            member = input("Member ID: ")
            book = int(input("Book ID: "))
            borrow(db, member, book)

        elif choice == MENU_RETURN:
            member = input("Member ID: ")
            book = int(input("Book ID: "))
            return_book(db, member, book)

        elif choice == MENU_EXIT:
            db.close()
            break

        else:
            print("Invalid choice")
if name == "main":
    main()
    