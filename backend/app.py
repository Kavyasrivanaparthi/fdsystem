import sqlite3
import os
import jinja2
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__, static_folder='.', static_url_path='/')
app.secret_key = 'super_secret_food_donation_key'
DATABASE = 'database.db'

# Force Flask to find HTML files no matter where they are
base_dir = os.path.dirname(os.path.abspath(__file__))
app.jinja_loader = jinja2.ChoiceLoader([
    jinja2.FileSystemLoader(base_dir),
    jinja2.FileSystemLoader(os.path.join(base_dir, 'templates'))
])

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS Users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT,
                password TEXT NOT NULL,
                role TEXT NOT NULL
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS Food (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                food_name TEXT NOT NULL,
                quantity TEXT NOT NULL,
                location_text TEXT NOT NULL,
                contact_number TEXT,
                latitude REAL,
                longitude REAL,
                expiry_time DATETIME NOT NULL,
                donor_id INTEGER NOT NULL,
                FOREIGN KEY (donor_id) REFERENCES Users (id)
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS Requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                food_id INTEGER NOT NULL,
                requester_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (food_id) REFERENCES Food (id),
                FOREIGN KEY (requester_id) REFERENCES Users (id)
            )
        ''')
        
        # Handle DB upgrades (if old DB exists without new columns)
        try:
            conn.execute("ALTER TABLE Users ADD COLUMN phone TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE Requests ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP")
        except sqlite3.OperationalError:
            pass
            
        # TODO: Re-enable default secure Admin creation later
        # admin = conn.execute("SELECT * FROM Users WHERE email = 'admin@foodrescue.com'").fetchone()
        # if not admin:
        #     admin_pw = generate_password_hash('admin123')
        #     conn.execute("INSERT INTO Users (name, email, phone, password, role) VALUES (?, ?, ?, ?, ?)",
        #                  ('System Admin', 'admin@foodrescue.com', '0000000000', admin_pw, 'Admin'))
        conn.commit()

# Initialize Database on startup
with app.app_context():
    init_db()

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        password = generate_password_hash(request.form['password'])
        role = request.form['role']
        
        try:
            with get_db() as conn:
                conn.execute('INSERT INTO Users (name, email, phone, password, role) VALUES (?, ?, ?, ?, ?)',
                             (name, email, phone, password, role))
                conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already exists.', 'error')
            
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        with get_db() as conn:
            user = conn.execute('SELECT * FROM Users WHERE email = ?', (email,)).fetchone()
            
        if user and check_password_hash(user['password'], password):
                
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']
            
            # Intercept Admin logins to require PIN
            if user['role'] == 'Admin':
                session['admin_verified'] = False
                flash('Please enter your security PIN.', 'info')
                return redirect(url_for('verify_pin'))
                
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'error')
            
    return render_template('login.html')

@app.route('/verify_pin', methods=['GET', 'POST'])
def verify_pin():
    if 'user_id' not in session or session.get('user_role') != 'Admin':
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        pin = request.form.get('pin')
        if pin == '6756':  # Fixed Development PIN
            session['admin_verified'] = True
            flash('Admin access verified successfully.', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid Security PIN.', 'error')
            
    return render_template('admin_pin.html')

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        # Simulation of sending reset link to email
        flash(f'An OTP and reset link has been sent to {email}.', 'success')
        return redirect(url_for('reset_password', email=email))
    return render_template('forgot_password.html')

@app.route('/reset_password/<email>', methods=['GET', 'POST'])
def reset_password(email):
    if request.method == 'POST':
        password = generate_password_hash(request.form['password'])
        with get_db() as conn:
            conn.execute('UPDATE Users SET password = ? WHERE email = ?', (password, email))
            conn.commit()
        flash('Password successfully reset! You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('reset_password.html', email=email)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('home'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    role = session.get('user_role')
    user_id = session.get('user_id')
    
    if role == 'Admin' and not session.get('admin_verified'):
        return redirect(url_for('verify_pin'))
        
    with get_db() as conn:
        if role in ['Admin']:
            stats = {
                'users_count': conn.execute('SELECT COUNT(*) FROM Users').fetchone()[0],
                'food_count': conn.execute('SELECT COUNT(*) FROM Food').fetchone()[0],
                'requests_count': conn.execute('SELECT COUNT(*) FROM Requests').fetchone()[0]
            }
            # Admin can also make donations, let's fetch their personal history too
            donations = conn.execute('SELECT * FROM Food WHERE donor_id = ? ORDER BY id DESC', (user_id,)).fetchall()
            total_pickups = conn.execute('SELECT COUNT(*) FROM Requests r JOIN Food f ON r.food_id = f.id WHERE f.donor_id = ? AND r.status = "Approved"', (user_id,)).fetchone()[0]
            return render_template('dashboard.html', stats=stats, donations=donations, total_donations=len(donations), total_pickups=total_pickups)
        elif role in ['Event Manager', 'Normal User']:
            donations = conn.execute('SELECT * FROM Food WHERE donor_id = ? ORDER BY id DESC', (user_id,)).fetchall()
            total_pickups = conn.execute('SELECT COUNT(*) FROM Requests r JOIN Food f ON r.food_id = f.id WHERE f.donor_id = ? AND r.status = "Approved"', (user_id,)).fetchone()[0]
            return render_template('dashboard.html', donations=donations, total_donations=len(donations), total_pickups=total_pickups)
        elif role in ['NGO', 'Charity']:
            return render_template('dashboard.html')
            
    return render_template('dashboard.html')

@app.route('/add_food', methods=['GET', 'POST'])
def add_food():
    if 'user_id' not in session or session.get('user_role') not in ['Event Manager', 'Normal User', 'Admin']:
        flash('Unauthorized access.', 'error')
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        food_name = request.form['food_name']
        quantity = request.form['quantity']
        location_text = request.form['location_text']
        expiry_time = request.form['expiry_time']
        contact_number = request.form.get('contact_number', '')
        
        # Safely parse GPS coordinates
        lat_input = request.form.get('latitude')
        lon_input = request.form.get('longitude')
        latitude = float(lat_input) if lat_input else None
        longitude = float(lon_input) if lon_input else None
        donor_id = session['user_id']
        
        with get_db() as conn:
            conn.execute('''INSERT INTO Food (food_name, quantity, location_text, contact_number, latitude, longitude, expiry_time, donor_id)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', (food_name, quantity, location_text, contact_number, latitude, longitude, expiry_time, donor_id))
            conn.commit()
        flash('Food donation added successfully!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('add_food.html')

@app.route('/view_food')
def view_food():
    current_time = datetime.now().strftime('%Y-%m-%dT%H:%M')
    try:
        with get_db() as conn:
            rows = conn.execute('''SELECT f.id, f.food_name, f.quantity, f.location_text, f.contact_number, f.latitude, f.longitude, f.expiry_time, u.name as donor_name 
                                         FROM Food f 
                                         JOIN Users u ON f.donor_id = u.id 
                                         WHERE f.expiry_time > ?''', (current_time,)).fetchall()
            
            # Convert sqlite3.Row objects to standard dictionaries so Jinja can safely serialize them to JSON
            food_items = [dict(row) for row in rows]
    except sqlite3.Error as e:
        print(f"Database error in view_food: {e}")
        food_items = []
        
    return render_template('view_food.html', food_items=food_items)

@app.route('/request_food/<int:food_id>', methods=['POST'])
def request_food(food_id):
    if 'user_id' not in session or session.get('user_role') not in ['NGO', 'Charity']:
        flash('Only NGOs and Charities can request food.', 'error')
        return redirect(url_for('view_food'))
        
    requester_id = session['user_id']
    try:
        with get_db() as conn:
            existing = conn.execute('SELECT * FROM Requests WHERE food_id = ? AND requester_id = ?', (food_id, requester_id)).fetchone()
            if existing:
                flash('You have already requested this food item.', 'error')
            else:
                conn.execute('INSERT INTO Requests (food_id, requester_id, status) VALUES (?, ?, ?)', (food_id, requester_id, 'Pending'))
                conn.commit()
                flash('Food request submitted successfully.', 'success')
    except sqlite3.Error as e:
        print(f"Database error in request_food: {e}")
        flash('An error occurred while submitting your request.', 'error')
    return redirect(url_for('requests_page'))

@app.route('/requests')
def requests_page():
    if 'user_id' not in session or session.get('user_role') not in ['NGO', 'Charity']:
        return redirect(url_for('dashboard'))
    user_id = session['user_id']
    try:
        with get_db() as conn:
            rows = conn.execute('''SELECT r.id, f.food_name, f.quantity, f.location_text, r.status, r.created_at FROM Requests r 
                                       JOIN Food f ON r.food_id = f.id WHERE r.requester_id = ? ORDER BY r.id DESC''', (user_id,)).fetchall()
            
            # Safely cast rows to dict so the template can properly iterate and access nested keys
            requests_data = [dict(row) for row in rows]
    except sqlite3.Error as e:
        print(f"Database error in requests_page: {e}")
        requests_data = []
        
    return render_template('requests.html', requests=requests_data)

@app.route('/admin-dashboard')
def admin_dashboard():
    if 'user_id' not in session or session.get('user_role') != 'Admin':
        flash('Unauthorized access.', 'error')
        return redirect(url_for('dashboard'))
        
    if not session.get('admin_verified'):
        return redirect(url_for('verify_pin'))
    
    try:
        with get_db() as conn:
            all_requests = conn.execute("""
                SELECT r.id, f.food_name, u.name as requester_name, r.status 
                FROM Requests r 
                JOIN Food f ON r.food_id = f.id 
                JOIN Users u ON r.requester_id = u.id 
                ORDER BY r.id DESC""").fetchall()
                
            all_users = conn.execute("SELECT id, name, email, phone, role FROM Users ORDER BY id DESC").fetchall()
            
            all_donations = conn.execute("""
                SELECT f.id, f.food_name, f.quantity, f.expiry_time, u.name as donor_name
                FROM Food f
                JOIN Users u ON f.donor_id = u.id
                ORDER BY f.id DESC""").fetchall()
    except sqlite3.Error as e:
        print(f"Database error in admin_dashboard: {e}")
        all_requests = []
        all_users = []
        all_donations = []
            
    return render_template('admin.html', all_requests=all_requests, all_users=all_users, all_donations=all_donations)

@app.route('/admin/request/<int:request_id>/<action>')
def manage_request(request_id, action):
    if 'user_id' not in session or session.get('user_role') != 'Admin':
        return redirect(url_for('dashboard'))
        
    if not session.get('admin_verified'):
        return redirect(url_for('verify_pin'))
        
    status = 'Approved' if action == 'approve' else 'Rejected'
    with get_db() as conn:
        conn.execute('UPDATE Requests SET status = ? WHERE id = ?', (status, request_id))
        conn.commit()
        flash(f'Request {status.lower()} successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/ngos')
def ngos_page():
    return render_template('ngos.html')

@app.route('/api/ngos')
def api_ngos():
    # Mock data to simulate backend database
    mock_ngos = [
        {
            "name": "Food Rescue Foundation",
            "location": "Downtown Metro Area",
            "contact": "+1 234-567-8901",
            "description": "Dedicated to redistributing surplus food to local shelters and community centers."
        },
        {
            "name": "Helping Hands Shelter",
            "location": "Northside District",
            "contact": "+1 987-654-3210",
            "description": "Providing daily meals and comprehensive support for individuals and families in need."
        },
        {
            "name": "City Harvest Initiative",
            "location": "West End Neighborhood",
            "contact": "+1 555-123-4567",
            "description": "Connecting restaurants with excess food to local community kitchens efficiently."
        }
    ]
    return {"ngos": mock_ngos}

if __name__ == '__main__':
    app.run(debug=True, port=5000)