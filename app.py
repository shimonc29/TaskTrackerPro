import os
import json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-for-mvp")

# Data file path
DATA_FILE = 'data.json'

def load_data():
    """Load data from JSON file"""
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"users": [], "admin": {"username": "admin", "password": "admin123"}}

def save_data(data):
    """Save data to JSON file"""
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_user_by_id(user_id):
    """Get user by ID"""
    data = load_data()
    for user in data['users']:
        if user['id'] == user_id:
            return user
    return None

def get_construction_phases():
    """Get list of construction phases in Hebrew"""
    return [
        "תחילת פרויקט",
        "חפירה ויסודות",
        "בניית שלד",
        "גמר חוץ",
        "התקנות",
        "גמר פנים",
        "בדיקות סיום",
        "מסירה"
    ]

@app.route('/')
def index():
    """Main page - redirect to tenant login"""
    return redirect(url_for('tenant_login'))

@app.route('/tenant/login', methods=['GET', 'POST'])
def tenant_login():
    """Tenant login page"""
    if request.method == 'POST':
        tenant_id = request.form.get('tenant_id')
        try:
            tenant_id = int(tenant_id)
            user = get_user_by_id(tenant_id)
            if user:
                session['user_id'] = tenant_id
                session['user_type'] = 'tenant'
                flash('התחברת בהצלחה!', 'success')
                return redirect(url_for('tenant_dashboard'))
            else:
                flash('מספר דייר לא נמצא', 'error')
        except ValueError:
            flash('מספר דייר לא תקין', 'error')
    
    return render_template('login.html')

@app.route('/tenant/dashboard')
def tenant_dashboard():
    """Tenant dashboard showing construction status"""
    if 'user_id' not in session or session.get('user_type') != 'tenant':
        return redirect(url_for('tenant_login'))
    
    user = get_user_by_id(session['user_id'])
    if not user:
        return redirect(url_for('tenant_login'))
    
    phases = get_construction_phases()
    current_phase_index = phases.index(user['status']) if user['status'] in phases else 0
    
    return render_template('tenant_dashboard.html', 
                         user=user, 
                         phases=phases, 
                         current_phase_index=current_phase_index)

@app.route('/tenant/contact', methods=['GET', 'POST'])
def tenant_contact():
    """Tenant contact form"""
    if 'user_id' not in session or session.get('user_type') != 'tenant':
        return redirect(url_for('tenant_login'))
    
    user = get_user_by_id(session['user_id'])
    if not user:
        return redirect(url_for('tenant_login'))
    
    if request.method == 'POST':
        message_content = request.form.get('message')
        if message_content:
            data = load_data()
            for i, u in enumerate(data['users']):
                if u['id'] == session['user_id']:
                    new_message = {
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "content": message_content,
                        "reply": None,
                        "status": "ממתין לתגובה"
                    }
                    data['users'][i]['messages'].append(new_message)
                    save_data(data)
                    flash('הפנייה נשלחה בהצלחה!', 'success')
                    return redirect(url_for('tenant_dashboard'))
        else:
            flash('נא להזין תוכן הודעה', 'error')
    
    return render_template('tenant_contact.html', user=user)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Admin login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        data = load_data()
        admin = data.get('admin', {})
        
        if username == admin.get('username') and password == admin.get('password'):
            session['user_type'] = 'admin'
            flash('התחברת כמנהל בהצלחה!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('שם משתמש או סיסמה שגויים', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    """Admin dashboard showing all tenants"""
    if session.get('user_type') != 'admin':
        return redirect(url_for('admin_login'))
    
    data = load_data()
    users = data.get('users', [])
    
    # Count pending messages
    for user in users:
        user['pending_messages'] = len([msg for msg in user['messages'] if msg.get('reply') is None])
    
    return render_template('admin_dashboard.html', users=users)

@app.route('/admin/tenant/<int:tenant_id>')
def admin_tenant_detail(tenant_id):
    """Admin view of specific tenant"""
    if session.get('user_type') != 'admin':
        return redirect(url_for('admin_login'))
    
    user = get_user_by_id(tenant_id)
    if not user:
        flash('דייר לא נמצא', 'error')
        return redirect(url_for('admin_dashboard'))
    
    phases = get_construction_phases()
    return render_template('admin_tenant_detail.html', user=user, phases=phases)

@app.route('/admin/update_status/<int:tenant_id>', methods=['POST'])
def update_status(tenant_id):
    """Update tenant construction status"""
    if session.get('user_type') != 'admin':
        return redirect(url_for('admin_login'))
    
    new_status = request.form.get('status')
    if new_status:
        data = load_data()
        for i, user in enumerate(data['users']):
            if user['id'] == tenant_id:
                data['users'][i]['status'] = new_status
                save_data(data)
                flash('סטטוס עודכן בהצלחה!', 'success')
                break
    
    return redirect(url_for('admin_tenant_detail', tenant_id=tenant_id))

@app.route('/admin/reply_message/<int:tenant_id>/<int:message_index>', methods=['POST'])
def reply_message(tenant_id, message_index):
    """Reply to tenant message"""
    if session.get('user_type') != 'admin':
        return redirect(url_for('admin_login'))
    
    reply_content = request.form.get('reply')
    if reply_content:
        data = load_data()
        for i, user in enumerate(data['users']):
            if user['id'] == tenant_id:
                if message_index < len(user['messages']):
                    data['users'][i]['messages'][message_index]['reply'] = reply_content
                    data['users'][i]['messages'][message_index]['status'] = 'נענה'
                    data['users'][i]['messages'][message_index]['reply_date'] = datetime.now().strftime("%Y-%m-%d %H:%M")
                    save_data(data)
                    flash('תגובה נשלחה בהצלחה!', 'success')
                break
    
    return redirect(url_for('admin_tenant_detail', tenant_id=tenant_id))

@app.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    flash('התנתקת בהצלחה', 'info')
    return redirect(url_for('tenant_login'))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
