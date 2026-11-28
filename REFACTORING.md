# Phase 3: Refactoring Log

Each refactoring is a separate commit on the `Ahmed` branch, so every before/after below is a
real diff (`git show <commit>`). Smell numbers refer to [CODE_SMELLS.md](CODE_SMELLS.md).
Complexity figures are from `radon cc` (cyclomatic complexity, CC).

| # | Commit    | Refactoring                          | Smells addressed |
|---|-----------|--------------------------------------|------------------|
| 1 | `bfa88d6` | Extract Method on `borrow()`         | #1 Long Method, #15 Feature Envy |
| 2 | `9fab7a5` | Replace Magic Number with Symbolic Constant | #4 Magic numbers, #5 Magic strings |
| 3 | `9b01a97` | Separate UI from business logic      | #2 Mixed responsibilities, #13 Lost result, #14 Error signalling by print, #12 Clock dependency, #9 Duplicated prompts |

**Safety net:** the 69 characterization tests from SWM-13 (`tests/test_characterization.py`)
were run before and after every step, unchanged. They check return values, exact console
output and database state, including the quirks Q1–Q11.

---

## Refactoring 1: Extract Method on `borrow()`  (`bfa88d6`)

| Item | Description |
|---|---|
| Code smell addressed | **Long Method** (#1): `borrow()` was 67 lines (75–141 in `b493fbc`), about a third of the program. One function did 3 lookups, 5 business rules, date maths, 2 writes, a commit and output. Also **Feature Envy** (#15). |
| Refactoring technique | **Extract Method** (Fowler). Each cohesive fragment became a named function: `find_member()`, `find_book()`, `count_active_loans()` (queries), `check_borrow_rules()` (the 5 rules, same order), `calculate_due_date()`, `create_loan()`. |
| Before | `borrow()` lines 75–141, 67 lines, CC 6 |
| After | `borrow()` lines 145–159, 15 lines, CC 2. Branching moved to `check_borrow_rules()` (21 lines, CC 6). Every other extracted function has CC 1. |
| Behaviour preserved? | Yes. The rules are evaluated in the original order and the first failure's message is printed. Writes happen only on success, followed by one commit. |
| Tests run / result | `pytest -q`: **69 passed** before, **69 passed** after. |

**Before** (`b493fbc`, abridged):
```python
def borrow(db, member_id, book_id):
    c = db.cursor()
    c.execute("SELECT id,status FROM members WHERE id=?", (member_id,))
    member = c.fetchone()
    if not member:
        print("Member not found")
        return False
    if member[1] != "ACTIVE":
        print("Member is not active")
        return False
    c.execute("SELECT available FROM books WHERE id=?", (book_id,))
    ...                                   # 2 more checks, date maths, INSERT, UPDATE
    db.commit()
    print("Book borrowed. Due:", due.date())
    return True
```

**After** (`bfa88d6`):
```python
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
```

---

## Refactoring 2: Replace Magic Number with Symbolic Constant  (`9fab7a5`)

| Item | Description |
|---|---|
| Code smell addressed | **Magic numbers** (#4): `3` (loan limit), `14` (loan period), an implicit fine of 1 per day, and `0`/`1` flags for availability and returned, some embedded in SQL text. **Magic strings** (#5): `"ACTIVE"` and the menu codes `"1"`–`"4"`. |
| Refactoring technique | **Replace Magic Number with Symbolic Constant** (Fowler). Module-level constants are grouped as business rules, stored codes and menu choices. The 0/1 flags embedded in SQL became `?` parameters. |
| Before | Literals at lines 103, 109, 113, 118, 123, 133, 161, 164, 169, 192, 196, 201, 206 (of `b493fbc`) |
| After | Constants at lines 5–22: `MAX_ACTIVE_LOANS = 3`, `LOAN_PERIOD_DAYS = 14`, `FINE_PER_DAY_LATE = 1`, `STATUS_ACTIVE`, `BOOK_AVAILABLE/UNAVAILABLE`, `LOAN_OPEN/RETURNED`, `MENU_SEARCH/BORROW/RETURN/EXIT`. Each requirement is now one line to change. |
| Behaviour preserved? | Yes. Every constant holds the literal it replaced. `fine = late * FINE_PER_DAY_LATE` equals `late` while the rate is 1. |
| Tests run / result | `pytest -q`: **69 passed**. |
| Not changed | The seed rows in `setup()` keep their literals. Seed data is a separate smell (#8). |

**Before:**
```python
if c.fetchone()[0] >= 3:
...
due = today + timedelta(days=14)
...
fine = late if late > 0 else 0
...
"UPDATE books SET available=0 WHERE id=?", (book_id,)
```

**After:**
```python
MAX_ACTIVE_LOANS = 3
LOAN_PERIOD_DAYS = 14
FINE_PER_DAY_LATE = 1
...
if count_active_loans(c, member_id) >= MAX_ACTIVE_LOANS:
...
return borrow_date + timedelta(days=LOAN_PERIOD_DAYS)
...
fine = late * FINE_PER_DAY_LATE if late > 0 else 0
...
"UPDATE books SET available=? WHERE id=?", (BOOK_UNAVAILABLE, book_id)
```

---

## Refactoring 3: Separate UI from business logic  (`9b01a97`)

| Item | Description |
|---|---|
| Code smell addressed | **Mixed responsibilities** (#2): every function combined SQL, rules and `print`. **Lost result** (#13): the fine was only printed. **Error signalling by print + False** (#14). **Hidden clock dependency** (#12). **Duplicated input prompts** (#9). |
| Refactoring technique | **Separate Domain from Presentation** (Fowler), using **Extract Function** and **Introduce Parameter Object / result object**. The file now has two layers. |
| Before | `search_books()` 59–74, `return_book()` 142–180 (39 lines, CC 4) and `main()` 181–211 (CC 6) each mixed I/O with logic. |
| After | **Business layer** (lines 83–237) never calls `print()` or `input()`. It contains `find_books()`, `borrow_book() → BorrowResult`, `return_loan() → ReturnResult`, `find_open_loan()`, `calculate_fine()` and `close_loan()`. `borrow_book` and `return_loan` take an optional `now`.<br>**UI layer** (lines 240–313) keeps the old public names `search_books()`, `borrow()` and `return_book()` with the same return values and output, and adds `print_menu()` and `ask_member_and_book()`. `return_book()` is now 11 lines, CC 3. `main()` is now 22 lines. |
| Behaviour preserved? | Yes. The console output is identical, character for character, and `main()` still crashes on a non-numeric book ID (quirk Q9 is kept on purpose). |
| Tests run / result | `pytest -q`: **69 characterization tests passed, unchanged**. In addition, **13 new tests** (`tests/test_business_layer.py`) call the business layer directly and assert that it returns results and prints nothing. Total: **82 passed**. |

**Before:**
```python
def return_book(db, member_id, book_id):
    c = db.cursor()
    c.execute("""SELECT id,due_date FROM loans ...""", (...))
    loan = c.fetchone()
    if not loan:
        print("Active loan not found")
        return False
    ...
    late = (today - due).days
    fine = late * FINE_PER_DAY_LATE if late > 0 else 0
    c.execute("UPDATE loans SET returned=? WHERE id=?", ...)
    c.execute("UPDATE books SET available=? WHERE id=?", ...)
    db.commit()
    print("Book returned")
    if fine:
        print("Fine:", fine)
    return True
```

**After:**
```python
# Business layer
def return_loan(db, member_id, book_id, now=None):
    c = db.cursor()
    loan = find_open_loan(c, member_id, book_id)
    if not loan:
        return ReturnResult(False, error="Active loan not found")
    loan_id, due_text = loan
    fine = calculate_fine(datetime.fromisoformat(due_text), now or datetime.now())
    close_loan(c, loan_id, book_id)
    db.commit()
    return ReturnResult(True, fine=fine)

# UI layer
def return_book(db, member_id, book_id):
    result = return_loan(db, member_id, book_id)
    if not result.success:
        print(result.error)
        return False
    print("Book returned")
    if result.fine:
        print("Fine:", result.fine)
    return True
```

---

## Evidence of behaviour preservation

| Stage | Commit | Characterization tests | Business-layer tests |
|---|---|---|---|
| Legacy baseline | `b493fbc` | 69 passed | n/a |
| After Refactoring 1 | `bfa88d6` | 69 passed | n/a |
| After Refactoring 2 | `9fab7a5` | 69 passed | n/a |
| After Refactoring 3 | `9b01a97` | 69 passed | 13 passed |

## Metrics (radon)

| Metric | Legacy `b493fbc` | Refactored `9b01a97` |
|---|---|---|
| `borrow()` length / CC | 67 lines / 6 | 9 lines / 2 (UI) + `borrow_book()` 14 lines / 3 |
| Longest function (excluding `setup`) | `borrow()` 67 lines | `check_borrow_rules()` 21 lines, `main()` 22 lines |
| Highest CC | 6 (`borrow`, `main`) | 6 (`check_borrow_rules`, `main`) |
| Functions / classes | 5 / 0 | 19 / 2 |
| LOC / SLOC | 214 / 170 | 318 / 224 |
| Functions doing console I/O (`print`/`input`) | 4 of 5 | 6 of 19 (UI layer only) |
| Functions mixing SQL with console I/O | 3 (`search_books`, `borrow`, `return_book`) | 0 |

The total line count grew because of named functions, docstrings, blank lines and the result
classes. The complexity that used to sit in one function is now spread across small,
single-purpose units.

## Out of scope (still open)

- Line 316 `if name == "main":` (smell #23 / Q11) is a **bug fix, not a refactoring**. It would
  change observable behaviour, so it should be a separate corrective-maintenance commit.
- Seed data in `setup()` (#8), raw SQL in each function (#3, which MR-02 addresses with a
  repository layer), and the `available` flag (#11, which MR-01 addresses) are left for the
  maintenance requests.
