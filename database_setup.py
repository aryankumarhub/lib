import sqlite3
from datetime import date, timedelta
# Connect to the database (this will create the file if it doesn't exist)
conn = sqlite3.connect('library.db')
cursor = conn.cursor()

# --- Create Users Table (Upgraded with Admin Role) ---
cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    password TEXT NOT NULL,
    is_admin BOOLEAN NOT NULL DEFAULT 0 -- NEW: 0 for False (normal user), 1 for True (admin)
);
''')

# --- Create Books Table (Upgraded with Dates) ---
cursor.execute('''
CREATE TABLE IF NOT EXISTS books (
    barcode_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    status TEXT NOT NULL,
    issued_to_id TEXT,
    issue_date DATE,
    due_date DATE,
    FOREIGN KEY (issued_to_id) REFERENCES users (id)
);
''')

# --- Create Library Info Table ---
cursor.execute('''
CREATE TABLE IF NOT EXISTS library_info (
    id INTEGER PRIMARY KEY,
    total_seats INTEGER NOT NULL,
    occupied_seats INTEGER NOT NULL
);
''')

# --- Add some initial dummy data for testing ---


# Add a test user
# Add a test user (now as an admin)
try:
    # The user's ID, name, password, and the new is_admin flag (1 for True)
    cursor.execute("INSERT INTO users (id, name, password, is_admin) VALUES (?, ?, ?, ?)", 
                   ('12345678', 'Krish', 'password123', 1))
except sqlite3.IntegrityError:
    print("User 'Krish' already exists.")

try:
    # To add a normal user, you must include the 'is_admin' column and set its value to 0
    cursor.execute("INSERT INTO users (id, name, password, is_admin) VALUES (?, ?, ?, ?)", 
                   ('87654321', 'Jock', 'password123', 0)) # Use 0 for a non-admin user
    print("User 'Jock' added successfully.")
except sqlite3.IntegrityError:
    print("User 'Jock' already exists.")

# Add some test books
try:
    cursor.execute("INSERT INTO books (barcode_id, title, author, status, issued_to_id, issue_date, due_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   ('LIB001', 'The Art of War', 'Sun Tzu', 'Available', None, None, None))
    cursor.execute("INSERT INTO books (barcode_id, title, author, status, issued_to_id, issue_date, due_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   ('LIB002', 'Meditations', 'Marcus Aurelius', 'Available', None, None, None))
except sqlite3.IntegrityError:
    print("Books already exist.")

# --- Add an OVERDUE test book for user 'Krish' ---
try:
    # Calculate dates in the past
    issue_date_past = date.today() - timedelta(days=10)
    due_date_past = date.today() - timedelta(days=3) # This is 3 days ago, so it's overdue

    cursor.execute("INSERT INTO books (barcode_id, title, author, status, issued_to_id, issue_date, due_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   ('LIB003', '1984', 'George Orwell', 'Issued', '12345678', issue_date_past, due_date_past))
    print("Added overdue test book.")
except sqlite3.IntegrityError:
    print("Overdue test book already exists.")
# Add initial library info with new values
try:
    cursor.execute("INSERT INTO library_info (id, total_seats, occupied_seats) VALUES (?, ?, ?)",
                   (1, 125, 58))
except sqlite3.IntegrityError:
    print("Library info already exists.")


# Save the changes and close the connection
conn.commit()
conn.close()

print("Database created and populated successfully!")