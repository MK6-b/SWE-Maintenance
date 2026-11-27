import sqlite3
from datetime import datetime, timedelta
DB = "library.db"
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
           WHERE member_id=? AND returned=0""",
        (member_id,)
    )
    return c.fetchone()[0]


def check_borrow_rules(c, member_id, book_id):
    """Return the reason the loan is refused, or None if it is allowed.

    Rules are checked in the original order; the first failure wins.
    """
    member = find_member(c, member_id)
    if not member:
        return "Member not found"
    if member[1] != "ACTIVE":
        return "Member is not active"

    book = find_book(c, book_id)
    if not book:
        return "Book not found"
    if book[0] == 0:
        return "Book is unavailable"

    if count_active_loans(c, member_id) >= 3:
        return "Borrowing limit reached"

    return None


def calculate_due_date(borrow_date):
    return borrow_date + timedelta(days=14)


def create_loan(c, member_id, book_id, borrow_date, due_date):
    c.execute(
        """INSERT INTO loans
           (member_id,book_id,borrow_date,due_date,returned)
           VALUES(?,?,?,?,0)""",
        (
            member_id,
            book_id,
            borrow_date.isoformat(),
            due_date.isoformat()
        )
    )
    c.execute(
        "UPDATE books SET available=0 WHERE id=?",
        (book_id,)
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
           WHERE member_id=? AND book_id=? AND returned=0""",
        (member_id, book_id)
    )

    loan = c.fetchone()

    if not loan:
        print("Active loan not found")
        return False

    loan_id = loan[0]
    due = datetime.fromisoformat(loan[1])
    today = datetime.now()

    late = (today - due).days
    fine = late if late > 0 else 0

    c.execute(
        "UPDATE loans SET returned=1 WHERE id=?",
        (loan_id,)
    )

    c.execute(
        "UPDATE books SET available=1 WHERE id=?",
        (book_id,)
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

        if choice == "1":
            text = input("Search: ")
            search_books(db, text)

        elif choice == "2":
            member = input("Member ID: ")
            book = int(input("Book ID: "))
            borrow(db, member, book)

        elif choice == "3":
            member = input("Member ID: ")
            book = int(input("Book ID: "))
            return_book(db, member, book)

        elif choice == "4":
            db.close()
            break

        else:
            print("Invalid choice")
if name == "main":
    main()
    