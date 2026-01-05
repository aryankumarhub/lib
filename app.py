import sqlite3
from datetime import date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session

app = Flask(__name__)
app.secret_key = 'your_very_secret_key_change_this_later'

def get_db_connection():
    """Creates a connection to the database."""
    conn = sqlite3.connect('library.db')
    conn.row_factory = sqlite3.Row
    return conn

# A simple decorator to protect routes that require a login
# Upgraded decorator to protect routes AND check for overdue books
# Upgraded decorator to ONLY check status, not flash messages
def login_required(f):
    def wrap(*args, **kwargs):
        if 'user_id' not in session:
            flash("You need to be logged in to see this page.", "error")
            return redirect(url_for('login'))
        
        # Silently check and update the account status on every page load
        conn = get_db_connection()
        today = date.today()
        overdue_books = conn.execute('SELECT * FROM books WHERE issued_to_id = ? AND due_date < ?',
                                     (session['user_id'], today)).fetchall()
        conn.close()
        session['account_blocked'] = bool(overdue_books) # True if the list is not empty
        
        return f(*args, **kwargs)
    wrap.__name__ = f.__name__
    return wrap

@app.route('/')
@login_required
def home():
    # Flash the block message ONLY when the user lands on the dashboard
    if session.get('account_blocked'):
        flash("Your account is blocked due to overdue books. Please return them to issue new ones.", "error")
    return render_template('dashboard.html', is_admin=session.get('is_admin', False))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles the login process."""
    if 'user_id' in session:
        return redirect(url_for('home'))

    error = None
    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        conn.close()

        if user and user['password'] == password:
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['is_admin'] = user['is_admin']
            return redirect(url_for('home'))
        else:
            error = 'Invalid Credentials. Please try again.'

    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    """Logs the user out by clearing the session."""
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for('login'))


@app.route('/library-info')
@login_required
def library_info():
    """Fetches and displays library statistics."""
    conn = get_db_connection()
    info = conn.execute('SELECT * FROM library_info WHERE id = 1').fetchone()
    conn.close()

    if info:
        # --- Core Calculations ---
        total = info['total_seats']
        occupied = info['occupied_seats']
        percentage = (occupied / total) * 100 if total > 0 else 0
        
        # --- New Stats Dictionary ---
        stats = {
            'total_seats': total,
            'occupied_seats': occupied,
            'available_seats': total - occupied,
            'occupancy_percentage': percentage,
            # --- Additional Information ---
            'peak_time': '3:00 PM',
            'hours': '9:00 AM - 9:00 PM',
            'avg_study_session': '1.5 Hours' # This is a great extra stat to add!
        }
    else: # Provide default values if table is empty
        stats = {
            'total_seats': 0, 'occupied_seats': 0, 'available_seats': 0,
            'occupancy_percentage': 0, 'peak_time': 'N/A', 'hours': 'N/A',
            'avg_study_session': 'N/A'
        }
    
    return render_template('library_info.html', stats=stats)
# --- END OF NEW FUNCTION ---

@app.route('/issue-book', methods=['GET', 'POST'])
@login_required
def issue_book():
    if session.get('account_blocked'):
        # If the account is blocked, don't even show the form.
        # Redirect them back to the return page.
        return redirect(url_for('return_book'))
    book = None
    if request.method == 'POST':
        barcode = request.form['barcode']
        action = request.form.get('action')

        conn = get_db_connection()

        if action == 'get_details':
            book = conn.execute('SELECT * FROM books WHERE barcode_id = ?', (barcode,)).fetchone()
            if not book:
                flash("Book with that barcode ID does not exist.", "error")

        elif action == 'confirm_issue':
            # --- NEW: Date Logic ---
            today = date.today()
            due = today + timedelta(days=7) # Set due date to 7 days from now

            # Update the book's status and add the dates
            conn.execute('UPDATE books SET status = ?, issued_to_id = ?, issue_date = ?, due_date = ? WHERE barcode_id = ?',
                         ('Issued', session['user_id'], today, due, barcode))
            conn.commit()
            flash(f"Book has been successfully issued. It is due on {due.strftime('%B %d, %Y')}.", "success")
            return redirect(url_for('issue_book'))

        conn.close()

    return render_template('issue_book.html', book=book)

@app.route('/return-book', methods=['GET', 'POST'])
@login_required
def return_book():
    conn = get_db_connection()

    if request.method == 'POST':
        barcode = request.form['barcode']
        # --- NEW: Clear the dates on return ---
        conn.execute('UPDATE books SET status = ?, issued_to_id = ?, issue_date = ?, due_date = ? WHERE barcode_id = ?',
                     ('Available', None, None, None, barcode))
        conn.commit()
        flash("Book returned successfully!", "success")
        conn.close()
        return redirect(url_for('return_book'))

    # Fetch issued books for the current user to display them
    issued_books = conn.execute('SELECT * FROM books WHERE issued_to_id = ?', 
                                (session['user_id'],)).fetchall()
    conn.close()

    return render_template('return_book.html', books=issued_books, today_date=date.today().isoformat())

@app.route('/catalog', methods=['GET', 'POST'])
@login_required
def catalog():
    books = []
    search_query = ""
    if request.method == 'POST':
        search_query = request.form['search_query']
        conn = get_db_connection()
        # The '%' are wildcards, so it finds any title/author that CONTAINS the query
        query_pattern = f"%{search_query}%"
        books = conn.execute('SELECT * FROM books WHERE title LIKE ? OR author LIKE ?',
                             (query_pattern, query_pattern)).fetchall()
        conn.close()
    
    return render_template('catalog.html', books=books, search_query=search_query)

# --- ADMIN SECTION ---

def admin_required(f):
    """A decorator to ensure the user is logged in AND is an admin."""
    def wrap(*args, **kwargs):
        if 'user_id' not in session:
            flash("You need to be logged in to see this page.", "error")
            return redirect(url_for('login'))
        
        conn = get_db_connection()
        # Fetch the user's admin status from the database
        user = conn.execute('SELECT is_admin FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        conn.close()

        if user and user['is_admin']:
            return f(*args, **kwargs) # If they are an admin, proceed
        else:
            flash("You do not have permission to access this page.", "error")
            return redirect(url_for('home')) # If not, send them to the regular dashboard
            
    wrap.__name__ = f.__name__
    return wrap

@app.route('/admin')
@admin_required
def admin_dashboard():
    """The main dashboard for the admin area."""
    return render_template('admin_dashboard.html')

@app.route('/admin/users')
@admin_required
def admin_users():
    """Page to view all registered users."""
    conn = get_db_connection()
    all_users = conn.execute('SELECT id, name, is_admin FROM users').fetchall()
    conn.close()
    return render_template('admin_users.html', users=all_users)

if __name__ == '__main__':
    app.run(debug=True)