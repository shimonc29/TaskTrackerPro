import os
import json
import uuid
import io
import csv
import secrets
import requests
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash
import logging
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
import openpyxl

# Configure logging
logging.basicConfig(level=logging.DEBUG)

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-for-mvp")

# Data file path
DATA_FILE = 'data.json'

# Upload configuration
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'gif', 'txt', 'xlsx', 'xls', 'ppt', 'pptx'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def load_data():
    """Load data from JSON file"""
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {
            "contractors": [
                {
                    "id": "admin",
                    "username": "admin",
                    "password": "admin123",
                    "company_name": "חברת בניה דוגמה",
                    "email": "admin@example.com",
                    "phone": "050-1234567",
                    "max_projects": 100,
                    "custom_phases": []
                }
            ],
            "projects": [
                {
                    "id": 1,
                    "contractor_id": "admin",
                    "tenant_id": 1,
                    "name": "משפחת כהן",
                    "email": "cohen@example.com",
                    "phone": "050-1234567",
                    "project_address": "שדרות העצמאות 7, תל אביב",
                    "status": "בניית שלד",
                    "estimated_completion": "2025-12-15",
                    "contractor_contact": "יוסי בנייה - 052-9876543",
                    "messages": []
                }
            ]
        }

def save_data(data):
    """Save data to JSON file"""
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_contractor_by_id(contractor_id):
    """Get contractor by ID"""
    data = load_data()
    for contractor in data['contractors']:
        if contractor['id'] == contractor_id:
            return contractor
    return None

def get_contractor_by_username(username):
    """Get contractor by username"""
    data = load_data()
    for contractor in data['contractors']:
        if contractor['username'] == username:
            return contractor
    return None

def get_project_by_tenant_id(tenant_id):
    """Get project by tenant ID"""
    data = load_data()
    for project in data['projects']:
        if project['tenant_id'] == tenant_id:
            return project
    return None

def get_contractor_projects(contractor_id):
    """Get all projects for a contractor"""
    data = load_data()
    return [project for project in data['projects'] if project['contractor_id'] == contractor_id]

def get_next_tenant_id():
    """Get next available tenant ID"""
    data = load_data()
    max_id = max([project['tenant_id'] for project in data['projects']], default=0)
    return max_id + 1

def get_construction_phases(contractor_id=None):
    """Get list of construction phases for a specific contractor"""
    if contractor_id:
        contractor = get_contractor_by_id(contractor_id)
        if contractor and contractor.get('custom_phases'):
            return contractor['custom_phases']
    
    # Default phases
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

def save_construction_phases(contractor_id, phases):
    """Save construction phases for a specific contractor"""
    data = load_data()
    for contractor in data['contractors']:
        if contractor['id'] == contractor_id:
            contractor['custom_phases'] = phases
            break
    save_data(data)

def get_sendgrid_credentials():
    """Get SendGrid API key and from email from Replit connector"""
    try:
        hostname = os.environ.get('REPLIT_CONNECTORS_HOSTNAME')
        repl_identity = os.environ.get('REPL_IDENTITY')
        web_repl_renewal = os.environ.get('WEB_REPL_RENEWAL')
        
        if repl_identity:
            x_replit_token = 'repl ' + repl_identity
        elif web_repl_renewal:
            x_replit_token = 'depl ' + web_repl_renewal
        else:
            logging.warning("No Replit token found for SendGrid")
            return None, None
        
        if not hostname:
            logging.warning("REPLIT_CONNECTORS_HOSTNAME not found")
            return None, None
        
        response = requests.get(
            f'https://{hostname}/api/v2/connection?include_secrets=true&connector_names=sendgrid',
            headers={
                'Accept': 'application/json',
                'X_REPLIT_TOKEN': x_replit_token
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('items') and len(data['items']) > 0:
                settings = data['items'][0].get('settings', {})
                api_key = settings.get('api_key')
                from_email = settings.get('from_email')
                if api_key and from_email:
                    return api_key, from_email
        
        logging.warning("SendGrid credentials not found in connector response")
        return None, None
    except Exception as e:
        logging.error(f"Error getting SendGrid credentials: {e}")
        return None, None

def send_welcome_email(to_email, tenant_id, temp_password, contractor_name, login_url):
    """Send welcome email with login credentials to tenant"""
    try:
        api_key, from_email = get_sendgrid_credentials()
        if not api_key or not from_email:
            logging.warning("SendGrid not configured, skipping email")
            return False
        
        subject = f"ברוכים הבאים למערכת מעקב הבנייה - {contractor_name}"
        
        html_content = f"""
        <div dir="rtl" style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <h2 style="color: #333;">שלום וברוכים הבאים!</h2>
            <p>נוצר עבורך חשבון במערכת מעקב הבנייה של <strong>{contractor_name}</strong>.</p>
            
            <div style="background-color: #f8f9fa; border: 1px solid #dee2e6; border-radius: 8px; padding: 20px; margin: 20px 0;">
                <h3 style="margin-top: 0; color: #495057;">פרטי ההתחברות שלך:</h3>
                <p><strong>מספר לקוח:</strong> {tenant_id}</p>
                <p><strong>מייל:</strong> {to_email}</p>
                <p><strong>סיסמא זמנית:</strong> {temp_password}</p>
            </div>
            
            <p style="color: #dc3545;"><strong>שים לב:</strong> בכניסה הראשונה תתבקש לשנות את הסיסמא.</p>
            
            <div style="text-align: center; margin: 30px 0;">
                <a href="{login_url}" style="background-color: #0d6efd; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; font-weight: bold;">כניסה למערכת</a>
            </div>
            
            <p>במערכת תוכל לעקוב אחרי התקדמות הפרויקט, לצפות בתמונות, להוריד מסמכים ולשלוח פניות.</p>
            
            <hr style="border: none; border-top: 1px solid #dee2e6; margin: 30px 0;">
            <p style="color: #6c757d; font-size: 12px;">הודעה זו נשלחה באופן אוטומטי ממערכת מעקב הבנייה.</p>
        </div>
        """
        
        message = Mail(
            from_email=from_email,
            to_emails=to_email,
            subject=subject,
            html_content=html_content
        )
        
        sg = SendGridAPIClient(api_key)
        response = sg.send(message)
        
        if response.status_code in [200, 201, 202]:
            logging.info(f"Welcome email sent to {to_email}")
            return True
        else:
            logging.error(f"SendGrid returned status {response.status_code}")
            return False
            
    except Exception as e:
        logging.error(f"Error sending welcome email: {e}")
        return False

def generate_temp_password():
    """Generate a secure temporary password for tenant"""
    return secrets.token_urlsafe(8)

def get_project_by_email_and_tenant_id(email, tenant_id):
    """Get project by email and tenant ID for secure login"""
    data = load_data()
    for project in data['projects']:
        if project['tenant_id'] == tenant_id and project.get('email', '').lower() == email.lower():
            return project
    return None

@app.route('/')
def index():
    """Main page - marketing landing page or direct tenant access"""
    tenant_id = request.args.get('tenant_id')
    if tenant_id:
        # Redirect to login page with tenant_id pre-filled
        return redirect(url_for('tenant_login', tenant_id=tenant_id))
    
    return render_template('landing.html')

@app.route('/tenant/login', methods=['GET', 'POST'])
def tenant_login():
    """Tenant login page with secure authentication"""
    prefill_tenant_id = request.args.get('tenant_id', '')
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        tenant_id = request.form.get('tenant_id', '')
        
        try:
            tenant_id = int(tenant_id)
            project = get_project_by_email_and_tenant_id(email, tenant_id)
            
            if project:
                # Check if project has password set
                if not project.get('password_hash'):
                    flash('חשבון זה טרם הופעל. אנא פנה לקבלן שלך.', 'error')
                    return render_template('login.html', prefill_tenant_id=prefill_tenant_id)
                
                # Verify password
                if check_password_hash(project['password_hash'], password):
                    session['tenant_id'] = tenant_id
                    session['project_id'] = project['id']
                    session['user_type'] = 'tenant'
                    
                    # Check if password change is required
                    if project.get('must_change_password'):
                        flash('נדרש לשנות את הסיסמא בכניסה הראשונה', 'info')
                        return redirect(url_for('tenant_change_password'))
                    
                    flash('התחברת בהצלחה!', 'success')
                    return redirect(url_for('tenant_dashboard'))
                else:
                    flash('סיסמא שגויה', 'error')
            else:
                flash('פרטי התחברות שגויים. בדוק את המייל ומספר הלקוח.', 'error')
        except ValueError:
            flash('מספר לקוח לא תקין', 'error')
    
    return render_template('login.html', prefill_tenant_id=prefill_tenant_id)

@app.route('/tenant/change-password', methods=['GET', 'POST'])
def tenant_change_password():
    """Tenant password change page"""
    if 'tenant_id' not in session or session.get('user_type') != 'tenant':
        return redirect(url_for('tenant_login'))
    
    project = get_project_by_tenant_id(session['tenant_id'])
    if not project:
        return redirect(url_for('tenant_login'))
    
    if request.method == 'POST':
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if len(new_password) < 6:
            flash('הסיסמא חייבת להכיל לפחות 6 תווים', 'error')
        elif new_password != confirm_password:
            flash('הסיסמאות אינן תואמות', 'error')
        else:
            # Update password
            data = load_data()
            for i, p in enumerate(data['projects']):
                if p['tenant_id'] == session['tenant_id']:
                    data['projects'][i]['password_hash'] = generate_password_hash(new_password)
                    data['projects'][i]['must_change_password'] = False
                    save_data(data)
                    flash('הסיסמא עודכנה בהצלחה!', 'success')
                    return redirect(url_for('tenant_dashboard'))
                    break
    
    return render_template('tenant_change_password.html', user=project)

@app.route('/tenant/dashboard')
def tenant_dashboard():
    """Tenant dashboard showing construction status"""
    if 'tenant_id' not in session or session.get('user_type') != 'tenant':
        return redirect(url_for('tenant_login'))
    
    project = get_project_by_tenant_id(session['tenant_id'])
    if not project:
        return redirect(url_for('tenant_login'))
    
    # Force password change if required
    if project.get('must_change_password'):
        flash('נדרש לשנות את הסיסמא בכניסה הראשונה', 'info')
        return redirect(url_for('tenant_change_password'))
    
    phases = get_construction_phases(project['contractor_id'])
    current_phase_index = phases.index(project['status']) if project['status'] in phases else 0
    
    return render_template('tenant_dashboard.html', 
                         user=project, 
                         phases=phases, 
                         current_phase_index=current_phase_index)

@app.route('/tenant/contact', methods=['GET', 'POST'])
def tenant_contact():
    """Tenant contact form"""
    if 'tenant_id' not in session or session.get('user_type') != 'tenant':
        return redirect(url_for('tenant_login'))
    
    project = get_project_by_tenant_id(session['tenant_id'])
    if not project:
        return redirect(url_for('tenant_login'))
    
    # Force password change if required
    if project.get('must_change_password'):
        return redirect(url_for('tenant_change_password'))
    
    if request.method == 'POST':
        message_content = request.form.get('message')
        if message_content:
            data = load_data()
            for i, p in enumerate(data['projects']):
                if p['tenant_id'] == session['tenant_id']:
                    new_message = {
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "content": message_content,
                        "reply": None,
                        "status": "ממתין לתגובה"
                    }
                    data['projects'][i]['messages'].append(new_message)
                    save_data(data)
                    flash('הפנייה נשלחה בהצלחה!', 'success')
                    return redirect(url_for('tenant_dashboard'))
        else:
            flash('נא להזין תוכן הודעה', 'error')
    
    return render_template('tenant_contact.html', user=project)

@app.route('/contractor/register', methods=['GET', 'POST'])
def contractor_register():
    """Contractor registration page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email')
        company_name = request.form.get('company_name')
        phone = request.form.get('phone')
        
        # Check if username already exists
        if get_contractor_by_username(username):
            flash('שם המשתמש כבר קיים במערכת', 'error')
            return render_template('contractor_register.html')
        
        # Check if email already exists
        data = load_data()
        for contractor in data['contractors']:
            if contractor['email'] == email:
                flash('כתובת האימייל כבר קיימת במערכת', 'error')
                return render_template('contractor_register.html')
        
        # Create new contractor
        new_contractor = {
            'id': str(len(data['contractors']) + 1),
            'username': username,
            'password': password,
            'company_name': company_name,
            'email': email,
            'phone': phone,
            'max_projects': 5,  # Basic plan
            'custom_phases': []
        }
        
        data['contractors'].append(new_contractor)
        save_data(data)
        
        flash('נרשמת בהצלחה! כעת תוכל להתחבר למערכת', 'success')
        return redirect(url_for('admin_login'))
    
    return render_template('contractor_register.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Contractor login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        contractor = get_contractor_by_username(username)
        
        if contractor and contractor.get('password') == password:
            session['user_type'] = 'contractor'
            session['contractor_id'] = contractor['id']
            flash('התחברת בהצלחה!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('שם משתמש או סיסמה שגויים', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    """Contractor dashboard showing all projects"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    contractor_id = session.get('contractor_id')
    projects = get_contractor_projects(contractor_id)
    
    # Count pending messages and documents
    data = load_data()
    for project in projects:
        project['pending_messages'] = len([msg for msg in project['messages'] if msg.get('reply') is None])
        project['documents_count'] = len([doc for doc in data.get('documents', []) if doc.get('tenant_id') == project.get('tenant_id')])
    
    return render_template('admin_dashboard.html', users=projects)

@app.route('/admin/phases', methods=['GET', 'POST'])
def admin_phases():
    """Contractor page to manage construction phases"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    contractor_id = session.get('contractor_id')
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'add_phase':
            new_phase = request.form.get('new_phase')
            if new_phase:
                phases = get_construction_phases(contractor_id)
                phases.append(new_phase)
                save_construction_phases(contractor_id, phases)
                flash('שלב חדש נוסף בהצלחה!', 'success')
        
        elif action == 'remove_phase':
            phase_index = int(request.form.get('phase_index'))
            phases = get_construction_phases(contractor_id)
            if 0 <= phase_index < len(phases):
                removed_phase = phases.pop(phase_index)
                save_construction_phases(contractor_id, phases)
                flash(f'שלב "{removed_phase}" נמחק בהצלחה!', 'success')
        
        elif action == 'reorder_phases':
            new_order = request.form.getlist('phases')
            if new_order:
                save_construction_phases(contractor_id, new_order)
                flash('סדר השלבים עודכן בהצלחה!', 'success')
        
        elif action == 'reset_phases':
            default_phases = [
                "תחילת פרויקט",
                "חפירה ויסודות", 
                "בניית שלד",
                "גמר חוץ",
                "התקנות",
                "גמר פנים",
                "בדיקות סיום",
                "מסירה"
            ]
            save_construction_phases(contractor_id, default_phases)
            flash('השלבים אופסו לברירת המחדל!', 'info')
        
        return redirect(url_for('admin_phases'))
    
    phases = get_construction_phases(contractor_id)
    return render_template('admin_phases.html', phases=phases)

@app.route('/admin/tenant/<int:tenant_id>')
def admin_tenant_detail(tenant_id):
    """Contractor view of specific project"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    project = get_project_by_tenant_id(tenant_id)
    if not project:
        flash('פרויקט לא נמצא', 'error')
        return redirect(url_for('admin_dashboard'))
    
    # Verify the project belongs to the contractor
    if project['contractor_id'] != session.get('contractor_id'):
        flash('אין לך הרשאה לצפות בפרויקט זה', 'error')
        return redirect(url_for('admin_dashboard'))
    
    phases = get_construction_phases(session.get('contractor_id'))
    return render_template('admin_tenant_detail.html', user=project, phases=phases)

@app.route('/admin/update_status/<int:tenant_id>', methods=['POST'])
def update_status(tenant_id):
    """Update project construction status"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    new_status = request.form.get('status')
    if new_status:
        data = load_data()
        for i, project in enumerate(data['projects']):
            if project['tenant_id'] == tenant_id and project['contractor_id'] == session.get('contractor_id'):
                data['projects'][i]['status'] = new_status
                save_data(data)
                flash('סטטוס עודכן בהצלחה!', 'success')
                break
    
    return redirect(url_for('admin_tenant_detail', tenant_id=tenant_id))

@app.route('/admin/reply_message/<int:tenant_id>/<int:message_index>', methods=['POST'])
def reply_message(tenant_id, message_index):
    """Reply to project message"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    reply_content = request.form.get('reply')
    if reply_content:
        data = load_data()
        for i, project in enumerate(data['projects']):
            if project['tenant_id'] == tenant_id and project['contractor_id'] == session.get('contractor_id'):
                if message_index < len(project['messages']):
                    data['projects'][i]['messages'][message_index]['reply'] = reply_content
                    data['projects'][i]['messages'][message_index]['status'] = 'נענה'
                    data['projects'][i]['messages'][message_index]['reply_date'] = datetime.now().strftime("%Y-%m-%d %H:%M")
                    save_data(data)
                    flash('תגובה נשלחה בהצלחה!', 'success')
                break
    
    return redirect(url_for('admin_tenant_detail', tenant_id=tenant_id))

@app.route('/admin/add_progress_note/<int:tenant_id>', methods=['POST'])
def add_progress_note(tenant_id):
    """Add a detailed progress note to a project"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    note_content = request.form.get('progress_note')
    if note_content:
        data = load_data()
        for i, project in enumerate(data['projects']):
            if project['tenant_id'] == tenant_id and project['contractor_id'] == session.get('contractor_id'):
                if 'progress_notes' not in data['projects'][i]:
                    data['projects'][i]['progress_notes'] = []
                
                new_note = {
                    'date': datetime.now().strftime("%Y-%m-%d %H:%M"),
                    'content': note_content
                }
                data['projects'][i]['progress_notes'].append(new_note)
                save_data(data)
                flash('עדכון התקדמות נוסף בהצלחה!', 'success')
                break
    else:
        flash('נא להזין תוכן עדכון', 'error')
    
    return redirect(url_for('admin_tenant_detail', tenant_id=tenant_id))

@app.route('/admin/reset_tenant_password/<int:tenant_id>', methods=['POST'])
def reset_tenant_password(tenant_id):
    """Reset tenant password and generate new temporary password"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    project = get_project_by_tenant_id(tenant_id)
    if not project or project['contractor_id'] != session.get('contractor_id'):
        flash('אין לך הרשאה לבצע פעולה זו', 'error')
        return redirect(url_for('admin_dashboard'))
    
    # Generate new temporary password
    temp_password = generate_temp_password()
    password_hash = generate_password_hash(temp_password)
    
    data = load_data()
    for i, p in enumerate(data['projects']):
        if p['tenant_id'] == tenant_id:
            data['projects'][i]['password_hash'] = password_hash
            data['projects'][i]['must_change_password'] = True
            save_data(data)
            
            success_message = f'<strong>סיסמא אופסה בהצלחה!</strong><br><br>'
            success_message += f'<div class="border rounded p-3 bg-light">'
            success_message += f'<strong>פרטי התחברות חדשים:</strong><br>'
            success_message += f'<i class="fas fa-id-card me-1"></i> מספר לקוח: <strong>{tenant_id}</strong><br>'
            success_message += f'<i class="fas fa-envelope me-1"></i> מייל: <strong>{project.get("email", "")}</strong><br>'
            success_message += f'<i class="fas fa-key me-1"></i> סיסמא זמנית חדשה: <strong>{temp_password}</strong><br>'
            success_message += f'</div><br>'
            success_message += f'<small class="text-muted">שלח ללקוח את הסיסמא הזמנית החדשה</small>'
            
            flash(success_message, 'success')
            break
    
    return redirect(url_for('admin_tenant_detail', tenant_id=tenant_id))

@app.route('/admin/add_project', methods=['GET', 'POST'])
def add_project():
    """Add new project for contractor"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    contractor_id = session.get('contractor_id')
    contractor = get_contractor_by_id(contractor_id)
    
    if request.method == 'POST':
        project_name = request.form.get('project_name')
        client_name = request.form.get('client_name')
        client_email = request.form.get('client_email')
        client_phone = request.form.get('client_phone')
        project_address = request.form.get('project_address')
        estimated_completion = request.form.get('estimated_completion')
        
        if all([project_name, client_name, project_address]):
            data = load_data()
            
            # Check if contractor can add more projects
            current_projects = len(get_contractor_projects(contractor_id))
            if current_projects >= contractor.get('max_projects', 10):
                flash('הגעת למספר הפרויקטים המקסימלי במנוי שלך', 'error')
                return render_template('admin_add_project.html', contractor=contractor)
            
            tenant_id = get_next_tenant_id()
            
            # Generate temporary password for tenant
            temp_password = generate_temp_password()
            password_hash = generate_password_hash(temp_password)
            
            new_project = {
                'id': len(data['projects']) + 1,
                'contractor_id': contractor_id,
                'tenant_id': tenant_id,
                'name': client_name,
                'email': client_email,
                'phone': client_phone,
                'project_address': project_address,
                'project_name': project_name,
                'status': 'תחילת פרויקט',
                'estimated_completion': estimated_completion,
                'contractor_contact': f"{contractor.get('company_name', 'קבלן')} - {contractor.get('phone', '')}",
                'messages': [],
                'password_hash': password_hash,
                'must_change_password': True
            }
            
            data['projects'].append(new_project)
            save_data(data)
            
            # Create access link for client
            base_url = request.url_root
            client_link = f"{base_url}tenant/login?tenant_id={tenant_id}"
            
            # Send welcome email with credentials
            email_sent = False
            if client_email:
                email_sent = send_welcome_email(
                    to_email=client_email,
                    tenant_id=tenant_id,
                    temp_password=temp_password,
                    contractor_name=contractor.get('company_name', 'קבלן'),
                    login_url=client_link
                )
            
            success_message = f'<strong>פרויקט חדש נוסף בהצלחה!</strong><br><br>'
            if email_sent:
                success_message += f'<div class="alert alert-success py-2"><i class="fas fa-check-circle me-1"></i> מייל עם פרטי הכניסה נשלח ללקוח!</div>'
            success_message += f'<div class="border rounded p-3 bg-light">'
            success_message += f'<strong>פרטי התחברות ללקוח:</strong><br>'
            success_message += f'<i class="fas fa-id-card me-1"></i> מספר לקוח: <strong>{tenant_id}</strong><br>'
            success_message += f'<i class="fas fa-envelope me-1"></i> מייל: <strong>{client_email}</strong><br>'
            success_message += f'<i class="fas fa-key me-1"></i> סיסמא זמנית: <strong>{temp_password}</strong><br>'
            success_message += f'</div><br>'
            success_message += f'<a href="{client_link}" target="_blank" class="btn btn-sm btn-primary"><i class="fas fa-link me-1"></i>קישור לכניסה</a> '
            if not email_sent and client_email:
                success_message += f'<small class="text-muted d-block mt-2"><i class="fas fa-exclamation-triangle me-1"></i>לא הצלחנו לשלוח מייל - שלח ללקוח את הפרטים ידנית</small>'
            
            flash(success_message, 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('אנא מלא את כל השדות הנדרשים', 'error')
    
    return render_template('admin_add_project.html', contractor=contractor)

@app.route('/admin/bulk_import', methods=['GET', 'POST'])
def bulk_import():
    """Bulk import projects from Excel/CSV file"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    contractor_id = session.get('contractor_id')
    contractor = get_contractor_by_id(contractor_id)
    
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('לא נבחר קובץ', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('לא נבחר קובץ', 'error')
            return redirect(request.url)
        
        if file and file.filename.endswith(('.xlsx', '.xls', '.csv')):
            try:
                data = load_data()
                imported_count = 0
                errors = []
                
                # Get current project count
                current_projects = len(get_contractor_projects(contractor_id))
                max_projects = contractor.get('max_projects', 100)
                
                rows = []
                if file.filename.endswith('.csv'):
                    # Handle CSV file
                    stream = io.StringIO(file.stream.read().decode('utf-8-sig'))
                    reader = csv.reader(stream)
                    next(reader, None)  # Skip header row
                    for row in reader:
                        rows.append(row)
                else:
                    # Handle Excel file
                    workbook = openpyxl.load_workbook(file)
                    sheet = workbook.active
                    for row in sheet.iter_rows(min_row=2, values_only=True):
                        rows.append(row)
                
                for row_num, row in enumerate(rows, start=2):
                    if current_projects + imported_count >= max_projects:
                        errors.append(f'הגעת למגבלת הפרויקטים ({max_projects})')
                        break
                    
                    if not row or (len(row) > 0 and row[0] is None) or (len(row) > 0 and row[0] == ''):
                        continue
                    
                    try:
                        # Expected columns: project_name, client_name, email, phone, address, completion_date
                        project_name = str(row[0]) if len(row) > 0 and row[0] else ''
                        client_name = str(row[1]) if len(row) > 1 and row[1] else ''
                        client_email = str(row[2]) if len(row) > 2 and row[2] else ''
                        client_phone = str(row[3]) if len(row) > 3 and row[3] else ''
                        project_address = str(row[4]) if len(row) > 4 and row[4] else ''
                        estimated_completion = str(row[5]) if len(row) > 5 and row[5] else ''
                        
                        if not project_name or not client_name:
                            errors.append(f'שורה {row_num}: חסרים שדות חובה')
                            continue
                        
                        tenant_id = get_next_tenant_id()
                        new_project = {
                            'id': len(data['projects']) + 1,
                            'contractor_id': contractor_id,
                            'tenant_id': tenant_id,
                            'name': client_name,
                            'email': client_email,
                            'phone': client_phone,
                            'project_address': project_address,
                            'project_name': project_name,
                            'status': 'תחילת פרויקט',
                            'estimated_completion': estimated_completion,
                            'contractor_contact': f"{contractor.get('company_name', 'קבלן')} - {contractor.get('phone', '')}",
                            'messages': []
                        }
                        
                        data['projects'].append(new_project)
                        imported_count += 1
                        
                    except Exception as e:
                        errors.append(f'שורה {row_num}: שגיאה בעיבוד - {str(e)}')
                
                save_data(data)
                
                if imported_count > 0:
                    flash(f'יובאו {imported_count} פרויקטים בהצלחה!', 'success')
                if errors:
                    flash(f'שגיאות: {"; ".join(errors[:5])}', 'warning')
                    
                return redirect(url_for('admin_dashboard'))
                
            except Exception as e:
                flash(f'שגיאה בקריאת הקובץ: {str(e)}', 'error')
        else:
            flash('נא להעלות קובץ Excel או CSV', 'error')
    
    return render_template('admin_bulk_import.html', contractor=contractor)

@app.route('/admin/bulk_update', methods=['GET', 'POST'])
def bulk_update():
    """Bulk update projects status"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    contractor_id = session.get('contractor_id')
    projects = get_contractor_projects(contractor_id)
    phases = get_construction_phases(contractor_id)
    
    if request.method == 'POST':
        action = request.form.get('action')
        selected_projects = request.form.getlist('selected_projects')
        
        if not selected_projects:
            flash('לא נבחרו פרויקטים', 'error')
            return redirect(request.url)
        
        data = load_data()
        updated_count = 0
        
        if action == 'update_status':
            new_status = request.form.get('new_status')
            if new_status:
                for i, project in enumerate(data['projects']):
                    if (str(project['tenant_id']) in selected_projects and 
                        project['contractor_id'] == contractor_id):
                        data['projects'][i]['status'] = new_status
                        updated_count += 1
        
        elif action == 'update_completion_date':
            new_date = request.form.get('new_date')
            if new_date:
                for i, project in enumerate(data['projects']):
                    if (str(project['tenant_id']) in selected_projects and 
                        project['contractor_id'] == contractor_id):
                        data['projects'][i]['estimated_completion'] = new_date
                        updated_count += 1
        
        save_data(data)
        flash(f'עודכנו {updated_count} פרויקטים בהצלחה!', 'success')
        return redirect(url_for('admin_dashboard'))
    
    return render_template('admin_bulk_update.html', projects=projects, phases=phases)

@app.route('/admin/send_email/<int:tenant_id>', methods=['GET', 'POST'])
def send_email(tenant_id):
    """Send email to client"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    project = get_project_by_tenant_id(tenant_id)
    if not project:
        flash('פרויקט לא נמצא', 'error')
        return redirect(url_for('admin_dashboard'))
    
    if project['contractor_id'] != session.get('contractor_id'):
        flash('אין לך הרשאה לפרויקט זה', 'error')
        return redirect(url_for('admin_dashboard'))
    
    contractor = get_contractor_by_id(session.get('contractor_id'))
    
    if request.method == 'POST':
        subject = request.form.get('subject')
        message_body = request.form.get('message')
        
        if not project.get('email'):
            flash('ללקוח זה לא הוגדר כתובת אימייל', 'error')
            return redirect(request.url)
        
        if not subject or not message_body:
            flash('נא למלא נושא ותוכן ההודעה', 'error')
            return redirect(request.url)
        
        sendgrid_api_key = os.environ.get('SENDGRID_API_KEY')
        if not sendgrid_api_key:
            flash('שירות המייל לא מוגדר. נא לפנות למנהל המערכת.', 'error')
            return redirect(request.url)
        
        try:
            # Build email content
            html_content = f'''
            <div dir="rtl" style="font-family: Arial, sans-serif;">
                <h2>{subject}</h2>
                <p>{message_body.replace(chr(10), '<br>')}</p>
                <hr>
                <p>בברכה,<br>{contractor.get('company_name', 'הקבלן שלך')}</p>
                <p style="color: #666; font-size: 12px;">
                    מייל זה נשלח ממערכת ניהול הפרויקטים
                </p>
            </div>
            '''
            
            message = Mail(
                from_email=os.environ.get('SENDGRID_FROM_EMAIL', 'noreply@example.com'),
                to_emails=project['email'],
                subject=subject,
                html_content=html_content
            )
            
            sg = SendGridAPIClient(sendgrid_api_key)
            response = sg.send(message)
            
            # Save email to project history
            data = load_data()
            for i, p in enumerate(data['projects']):
                if p['tenant_id'] == tenant_id:
                    if 'emails_sent' not in data['projects'][i]:
                        data['projects'][i]['emails_sent'] = []
                    data['projects'][i]['emails_sent'].append({
                        'date': datetime.now().strftime("%Y-%m-%d %H:%M"),
                        'subject': subject,
                        'message': message_body,
                        'status': 'sent'
                    })
                    save_data(data)
                    break
            
            flash(f'המייל נשלח בהצלחה ל-{project["email"]}', 'success')
            return redirect(url_for('admin_tenant_detail', tenant_id=tenant_id))
            
        except Exception as e:
            logging.error(f'Error sending email: {str(e)}')
            flash(f'שגיאה בשליחת המייל: {str(e)}', 'error')
    
    return render_template('admin_send_email.html', project=project, contractor=contractor)

@app.route('/admin/download_template')
def download_template():
    """Download Excel template for bulk import"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    # Create Excel template
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = 'פרויקטים'
    
    # Add headers
    headers = ['שם פרויקט', 'שם לקוח', 'אימייל', 'טלפון', 'כתובת', 'תאריך מסירה משוער']
    for col, header in enumerate(headers, 1):
        sheet.cell(row=1, column=col, value=header)
        sheet.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 20
    
    # Add example row
    example = ['פרויקט לדוגמה', 'ישראל ישראלי', 'example@email.com', '050-1234567', 'רחוב הדוגמה 1, תל אביב', '2025-12-31']
    for col, value in enumerate(example, 1):
        sheet.cell(row=2, column=col, value=value)
    
    # Save to bytes
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name='template_projects.xlsx'
    )

@app.route('/upload_document/<int:tenant_id>', methods=['GET', 'POST'])
def upload_document(tenant_id):
    """Upload document for project"""
    project = get_project_by_tenant_id(tenant_id)
    if not project:
        flash('פרויקט לא נמצא', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        # Check if file was uploaded
        if 'file' not in request.files:
            flash('לא נבחר קובץ', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('לא נבחר קובץ', 'error')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            # Create unique filename
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            
            # Create project folder if not exists
            project_folder = os.path.join(app.config['UPLOAD_FOLDER'], str(tenant_id))
            os.makedirs(project_folder, exist_ok=True)
            
            file_path = os.path.join(project_folder, unique_filename)
            file.save(file_path)
            
            # Get file info
            file_size = os.path.getsize(file_path)
            file_type = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
            
            # Save document info to JSON
            data = load_data()
            if 'documents' not in data:
                data['documents'] = []
            
            document = {
                'id': len(data['documents']) + 1,
                'project_id': project['id'],
                'tenant_id': tenant_id,
                'filename': unique_filename,
                'original_filename': filename,
                'file_path': file_path,
                'file_size': file_size,
                'file_type': file_type,
                'category': request.form.get('category', 'אחר'),
                'description': request.form.get('description', ''),
                'uploaded_by': 'contractor' if session.get('user_type') == 'admin' else 'client',
                'uploaded_at': datetime.now().isoformat()
            }
            
            data['documents'].append(document)
            save_data(data)
            
            flash('מסמך הועלה בהצלחה', 'success')
            return redirect(url_for('project_documents', tenant_id=tenant_id))
        else:
            flash('סוג קובץ לא נתמך', 'error')
    
    return render_template('upload_document.html', project=project, tenant_id=tenant_id)

@app.route('/project_documents/<int:tenant_id>')
def project_documents(tenant_id):
    """View documents for project"""
    project = get_project_by_tenant_id(tenant_id)
    if not project:
        flash('פרויקט לא נמצא', 'error')
        return redirect(url_for('index'))
    
    data = load_data()
    documents = [doc for doc in data.get('documents', []) if doc.get('tenant_id') == tenant_id]
    
    # Sort by upload date, newest first
    documents.sort(key=lambda x: x.get('uploaded_at', ''), reverse=True)
    
    return render_template('project_documents.html', project=project, documents=documents, tenant_id=tenant_id)

@app.route('/download_document/<int:document_id>')
def download_document(document_id):
    """Download document"""
    data = load_data()
    document = next((doc for doc in data.get('documents', []) if doc.get('id') == document_id), None)
    
    if not document:
        flash('מסמך לא נמצא', 'error')
        return redirect(url_for('index'))
    
    file_path = document['file_path']
    if not os.path.exists(file_path):
        flash('קובץ לא קיים', 'error')
        return redirect(url_for('project_documents', tenant_id=document['tenant_id']))
    
    return send_file(file_path, as_attachment=True, download_name=document['original_filename'])

@app.route('/delete_document/<int:document_id>')
def delete_document(document_id):
    """Delete document"""
    data = load_data()
    document = next((doc for doc in data.get('documents', []) if doc.get('id') == document_id), None)
    
    if not document:
        flash('מסמך לא נמצא', 'error')
        return redirect(url_for('index'))
    
    # Check permissions
    if session.get('user_type') == 'admin':
        # Admin can delete any document
        pass
    elif session.get('user_type') == 'tenant' and session.get('tenant_id') == document['tenant_id']:
        # Tenant can only delete their own documents
        pass
    else:
        flash('אין לך הרשאה למחוק מסמך זה', 'error')
        return redirect(url_for('project_documents', tenant_id=document['tenant_id']))
    
    # Delete file
    if os.path.exists(document['file_path']):
        os.remove(document['file_path'])
    
    # Remove from data
    data['documents'] = [doc for doc in data['documents'] if doc.get('id') != document_id]
    save_data(data)
    
    flash('מסמך נמחק בהצלחה', 'success')
    return redirect(url_for('project_documents', tenant_id=document['tenant_id']))

@app.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    flash('התנתקת בהצלחה', 'info')
    return redirect(url_for('tenant_login'))

# ========== PROJECT PHOTOS ROUTES ==========

ALLOWED_IMAGE_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'webp'}

def allowed_image(filename):
    """Check if file is an allowed image type"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS

@app.route('/admin/project/<int:tenant_id>/photos')
def admin_project_photos(tenant_id):
    """View and manage project photos - contractor view"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    project = get_project_by_tenant_id(tenant_id)
    if not project:
        flash('פרויקט לא נמצא', 'error')
        return redirect(url_for('admin_dashboard'))
    
    if project['contractor_id'] != session.get('contractor_id'):
        flash('אין לך הרשאה לצפות בפרויקט זה', 'error')
        return redirect(url_for('admin_dashboard'))
    
    data = load_data()
    photos = [p for p in data.get('project_photos', []) if p.get('tenant_id') == tenant_id]
    photos.sort(key=lambda x: x.get('taken_at', x.get('created_at', '')), reverse=True)
    
    phases = get_construction_phases(session.get('contractor_id'))
    
    return render_template('admin_project_photos.html', 
                         project=project, 
                         photos=photos, 
                         phases=phases,
                         tenant_id=tenant_id)

@app.route('/admin/project/<int:tenant_id>/photos/upload', methods=['POST'])
def upload_project_photo(tenant_id):
    """Upload a new project photo"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    project = get_project_by_tenant_id(tenant_id)
    if not project:
        flash('פרויקט לא נמצא', 'error')
        return redirect(url_for('admin_dashboard'))
    
    if project['contractor_id'] != session.get('contractor_id'):
        flash('אין לך הרשאה להעלות תמונות לפרויקט זה', 'error')
        return redirect(url_for('admin_dashboard'))
    
    if 'photo' not in request.files:
        flash('לא נבחרה תמונה', 'error')
        return redirect(url_for('admin_project_photos', tenant_id=tenant_id))
    
    file = request.files['photo']
    if file.filename == '':
        flash('לא נבחרה תמונה', 'error')
        return redirect(url_for('admin_project_photos', tenant_id=tenant_id))
    
    if file and allowed_image(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        
        photos_folder = os.path.join(app.config['UPLOAD_FOLDER'], 'photos', str(tenant_id))
        os.makedirs(photos_folder, exist_ok=True)
        
        file_path = os.path.join(photos_folder, unique_filename)
        file.save(file_path)
        
        data = load_data()
        if 'project_photos' not in data:
            data['project_photos'] = []
        
        photo = {
            'id': len(data['project_photos']) + 1,
            'project_id': project['id'],
            'tenant_id': tenant_id,
            'contractor_id': session.get('contractor_id'),
            'filename': unique_filename,
            'original_filename': filename,
            'file_path': file_path,
            'image_url': f"/static/uploads/photos/{tenant_id}/{unique_filename}",
            'stage': request.form.get('stage', 'אחר'),
            'caption': request.form.get('caption', ''),
            'taken_at': request.form.get('taken_at', datetime.now().strftime("%Y-%m-%d")),
            'created_at': datetime.now().isoformat(),
            'uploaded_by': 'contractor'
        }
        
        data['project_photos'].append(photo)
        save_data(data)
        
        flash('תמונה הועלתה בהצלחה!', 'success')
    else:
        flash('סוג קובץ לא נתמך. אנא העלה תמונה בפורמט JPG, PNG או GIF', 'error')
    
    return redirect(url_for('admin_project_photos', tenant_id=tenant_id))

@app.route('/admin/project/photo/<int:photo_id>/delete')
def delete_project_photo(photo_id):
    """Delete a project photo"""
    if session.get('user_type') != 'contractor':
        return redirect(url_for('admin_login'))
    
    data = load_data()
    photo = next((p for p in data.get('project_photos', []) if p.get('id') == photo_id), None)
    
    if not photo:
        flash('תמונה לא נמצאה', 'error')
        return redirect(url_for('admin_dashboard'))
    
    if photo.get('contractor_id') != session.get('contractor_id'):
        flash('אין לך הרשאה למחוק תמונה זו', 'error')
        return redirect(url_for('admin_dashboard'))
    
    tenant_id = photo['tenant_id']
    
    if os.path.exists(photo['file_path']):
        os.remove(photo['file_path'])
    
    data['project_photos'] = [p for p in data['project_photos'] if p.get('id') != photo_id]
    save_data(data)
    
    flash('תמונה נמחקה בהצלחה', 'success')
    return redirect(url_for('admin_project_photos', tenant_id=tenant_id))

@app.route('/tenant/photos')
def tenant_photos():
    """View project photos - tenant view (gallery)"""
    if 'tenant_id' not in session or session.get('user_type') != 'tenant':
        return redirect(url_for('tenant_login'))
    
    project = get_project_by_tenant_id(session['tenant_id'])
    if not project:
        return redirect(url_for('tenant_login'))
    
    # Force password change if required
    if project.get('must_change_password'):
        return redirect(url_for('tenant_change_password'))
    
    data = load_data()
    photos = [p for p in data.get('project_photos', []) if p.get('tenant_id') == session['tenant_id']]
    photos.sort(key=lambda x: x.get('taken_at', x.get('created_at', '')), reverse=True)
    
    photos_by_stage = {}
    for photo in photos:
        stage = photo.get('stage', 'אחר')
        if stage not in photos_by_stage:
            photos_by_stage[stage] = []
        photos_by_stage[stage].append(photo)
    
    photos_by_month = {}
    for photo in photos:
        date_str = photo.get('taken_at', photo.get('created_at', ''))[:7]
        if date_str:
            if date_str not in photos_by_month:
                photos_by_month[date_str] = []
            photos_by_month[date_str].append(photo)
    
    return render_template('tenant_photos.html', 
                         user=project, 
                         photos=photos,
                         photos_by_stage=photos_by_stage,
                         photos_by_month=photos_by_month)

# ========== SUPER ADMIN ROUTES ==========

@app.route('/superadmin/login', methods=['GET', 'POST'])
def superadmin_login():
    """Super admin login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        data = load_data()
        superadmin = data.get('superadmin', {})
        
        # Verify superadmin exists and has password hash
        if not superadmin or not superadmin.get('password_hash'):
            flash('שגיאה במערכת - אנא פנה למפתח', 'error')
            return render_template('superadmin_login.html')
        
        # Verify username and password hash
        try:
            if (username == superadmin.get('username') and 
                check_password_hash(superadmin.get('password_hash'), password)):
                session['user_type'] = 'superadmin'
                session['superadmin'] = True
                session['superadmin_username'] = username
                flash('התחברת בהצלחה כמנהל ראשי!', 'success')
                return redirect(url_for('superadmin_dashboard'))
            else:
                flash('שם משתמש או סיסמה שגויים', 'error')
        except ValueError:
            flash('שגיאה באימות - אנא פנה למפתח', 'error')
    
    return render_template('superadmin_login.html')

@app.route('/superadmin/dashboard')
def superadmin_dashboard():
    """Super admin dashboard - overview of all contractors and projects"""
    if not session.get('superadmin'):
        return redirect(url_for('superadmin_login'))
    
    data = load_data()
    contractors = data.get('contractors', [])
    projects = data.get('projects', [])
    documents = data.get('documents', [])
    
    # Calculate statistics
    total_contractors = len(contractors)
    active_contractors = len([c for c in contractors if c.get('is_active', True)])
    total_projects = len(projects)
    total_documents = len(documents)
    
    # Add project count to each contractor
    for contractor in contractors:
        contractor['project_count'] = len([p for p in projects if p['contractor_id'] == contractor['id']])
        contractor['message_count'] = sum(len(p.get('messages', [])) for p in projects if p['contractor_id'] == contractor['id'])
    
    stats = {
        'total_contractors': total_contractors,
        'active_contractors': active_contractors,
        'total_projects': total_projects,
        'total_documents': total_documents
    }
    
    return render_template('superadmin_dashboard.html', contractors=contractors, stats=stats)

@app.route('/superadmin/contractors')
def superadmin_contractors():
    """List all contractors"""
    if not session.get('superadmin'):
        return redirect(url_for('superadmin_login'))
    
    data = load_data()
    contractors = data.get('contractors', [])
    projects = data.get('projects', [])
    
    # Add project count to each contractor
    for contractor in contractors:
        contractor['project_count'] = len([p for p in projects if p['contractor_id'] == contractor['id']])
    
    return render_template('superadmin_contractors.html', contractors=contractors)

@app.route('/superadmin/contractor/<contractor_id>')
def superadmin_contractor_detail(contractor_id):
    """View contractor details"""
    if not session.get('superadmin'):
        return redirect(url_for('superadmin_login'))
    
    contractor = get_contractor_by_id(contractor_id)
    if not contractor:
        flash('קבלן לא נמצא', 'error')
        return redirect(url_for('superadmin_contractors'))
    
    projects = get_contractor_projects(contractor_id)
    data = load_data()
    
    # Add message and document counts
    for project in projects:
        project['pending_messages'] = len([msg for msg in project.get('messages', []) if msg.get('reply') is None])
        project['documents_count'] = len([doc for doc in data.get('documents', []) if doc.get('tenant_id') == project.get('tenant_id')])
    
    return render_template('superadmin_contractor_detail.html', contractor=contractor, projects=projects)

@app.route('/superadmin/contractor/<contractor_id>/edit', methods=['GET', 'POST'])
def superadmin_edit_contractor(contractor_id):
    """Edit contractor details"""
    if not session.get('superadmin'):
        return redirect(url_for('superadmin_login'))
    
    data = load_data()
    contractor_index = None
    contractor = None
    
    for i, c in enumerate(data['contractors']):
        if c['id'] == contractor_id:
            contractor_index = i
            contractor = c
            break
    
    if not contractor:
        flash('קבלן לא נמצא', 'error')
        return redirect(url_for('superadmin_contractors'))
    
    if request.method == 'POST':
        data['contractors'][contractor_index]['company_name'] = request.form.get('company_name')
        data['contractors'][contractor_index]['email'] = request.form.get('email')
        data['contractors'][contractor_index]['phone'] = request.form.get('phone')
        data['contractors'][contractor_index]['max_projects'] = int(request.form.get('max_projects', 10))
        
        # Update password if provided
        new_password = request.form.get('new_password')
        if new_password:
            data['contractors'][contractor_index]['password'] = new_password
        
        save_data(data)
        flash('פרטי הקבלן עודכנו בהצלחה!', 'success')
        return redirect(url_for('superadmin_contractor_detail', contractor_id=contractor_id))
    
    return render_template('superadmin_edit_contractor.html', contractor=contractor)

@app.route('/superadmin/contractor/<contractor_id>/toggle_active', methods=['POST'])
def superadmin_toggle_contractor(contractor_id):
    """Toggle contractor active status"""
    if not session.get('superadmin'):
        return redirect(url_for('superadmin_login'))
    
    data = load_data()
    for i, contractor in enumerate(data['contractors']):
        if contractor['id'] == contractor_id:
            data['contractors'][i]['is_active'] = not contractor.get('is_active', True)
            save_data(data)
            status = 'הופעל' if data['contractors'][i]['is_active'] else 'הושבת'
            flash(f'חשבון הקבלן {status} בהצלחה!', 'success')
            break
    
    return redirect(url_for('superadmin_contractors'))

@app.route('/superadmin/projects')
def superadmin_projects():
    """List all projects in the system"""
    if not session.get('superadmin'):
        return redirect(url_for('superadmin_login'))
    
    data = load_data()
    projects = data.get('projects', [])
    contractors = {c['id']: c for c in data.get('contractors', [])}
    
    # Add contractor info and counts to each project
    for project in projects:
        contractor = contractors.get(project['contractor_id'], {})
        project['contractor_name'] = contractor.get('company_name', 'לא ידוע')
        project['pending_messages'] = len([msg for msg in project.get('messages', []) if msg.get('reply') is None])
        project['documents_count'] = len([doc for doc in data.get('documents', []) if doc.get('tenant_id') == project.get('tenant_id')])
    
    return render_template('superadmin_projects.html', projects=projects)

@app.route('/superadmin/logout')
def superadmin_logout():
    """Logout super admin"""
    session.clear()
    flash('התנתקת בהצלחה', 'info')
    return redirect(url_for('superadmin_login'))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
