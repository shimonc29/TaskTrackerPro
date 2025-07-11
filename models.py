from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import uuid

db = SQLAlchemy()

class Contractor(UserMixin, db.Model):
    """קבלן - המשתמש הראשי שמנהל פרויקטים"""
    __tablename__ = 'contractors'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    company_name = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(20))
    
    # מערכת הרישוי
    is_active = db.Column(db.Boolean, default=True)
    subscription_plan = db.Column(db.String(50), default='basic')  # basic, premium, enterprise
    max_projects = db.Column(db.Integer, default=10)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # יחסים
    projects = db.relationship('Project', backref='contractor', lazy=True, cascade='all, delete-orphan')
    custom_phases = db.relationship('CustomPhase', backref='contractor', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_custom_phases(self):
        """קבלת שלבי הבניה המותאמים אישית"""
        phases = CustomPhase.query.filter_by(contractor_id=self.id).order_by(CustomPhase.order).all()
        if not phases:
            # אם אין שלבים מותאמים, החזר ברירת מחדל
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
        return [phase.name for phase in phases]
    
    def can_add_project(self):
        """בדיקה אם הקבלן יכול להוסיף פרויקט נוסף"""
        return len(self.projects) < self.max_projects

class CustomPhase(db.Model):
    """שלבי בניה מותאמים אישית לכל קבלן"""
    __tablename__ = 'custom_phases'
    
    id = db.Column(db.Integer, primary_key=True)
    contractor_id = db.Column(db.String(36), db.ForeignKey('contractors.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    order = db.Column(db.Integer, nullable=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Project(db.Model):
    """פרויקט בניה"""
    __tablename__ = 'projects'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    contractor_id = db.Column(db.String(36), db.ForeignKey('contractors.id'), nullable=False)
    
    # פרטי הפרויקט
    project_name = db.Column(db.String(200), nullable=False)
    client_name = db.Column(db.String(200), nullable=False)
    client_email = db.Column(db.String(120))
    client_phone = db.Column(db.String(20))
    project_address = db.Column(db.String(300), nullable=False)
    
    # מספר דייר למערכת
    tenant_id = db.Column(db.Integer, unique=True, nullable=False)
    
    # סטטוס הפרויקט
    current_phase = db.Column(db.String(200), nullable=False, default="תחילת פרויקט")
    estimated_completion = db.Column(db.Date)
    actual_completion = db.Column(db.Date)
    
    # מידע נוסף
    project_value = db.Column(db.Numeric(10, 2))
    notes = db.Column(db.Text)
    
    # סטטוס כללי
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # יחסים
    messages = db.relationship('Message', backref='project', lazy=True, cascade='all, delete-orphan')
    documents = db.relationship('Document', backref='project', lazy=True, cascade='all, delete-orphan')
    
    def get_pending_messages_count(self):
        """ספירת הודעות ממתינות"""
        return Message.query.filter_by(project_id=self.id, reply=None).count()
    
    def get_documents_count(self):
        """ספירת מסמכים"""
        return Document.query.filter_by(project_id=self.id).count()

class Message(db.Model):
    """הודעות בין דיירים לקבלנים"""
    __tablename__ = 'messages'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.String(36), db.ForeignKey('projects.id'), nullable=False)
    
    # תוכן ההודעה
    content = db.Column(db.Text, nullable=False)
    reply = db.Column(db.Text)
    
    # סטטוס
    status = db.Column(db.String(50), default="ממתין לתגובה")  # ממתין לתגובה, נענה
    
    # תאריכים
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    replied_at = db.Column(db.DateTime)
    
    def format_date(self):
        """פורמט תאריך בעברית"""
        return self.created_at.strftime("%d/%m/%Y %H:%M")
    
    def format_reply_date(self):
        """פורמט תאריך תגובה בעברית"""
        if self.replied_at:
            return self.replied_at.strftime("%d/%m/%Y %H:%M")
        return None

class Document(db.Model):
    """מסמכים שמורים עבור פרויקט"""
    __tablename__ = 'documents'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.String(36), db.ForeignKey('projects.id'), nullable=False)
    
    # פרטי המסמך
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    file_type = db.Column(db.String(50), nullable=False)
    
    # קטגוריה
    category = db.Column(db.String(100), nullable=False)  # חוזה, הצעת מחיר, אישור, תוכנית, אחר
    description = db.Column(db.Text)
    
    # מי העלה
    uploaded_by = db.Column(db.String(50), nullable=False)  # contractor או client
    
    # תאריכים
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def format_upload_date(self):
        """פורמט תאריך העלאה"""
        return self.uploaded_at.strftime("%d/%m/%Y %H:%M")
    
    def format_file_size(self):
        """פורמט גודל קובץ"""
        if self.file_size < 1024:
            return f"{self.file_size} B"
        elif self.file_size < 1024 * 1024:
            return f"{self.file_size // 1024} KB"
        else:
            return f"{self.file_size // (1024 * 1024)} MB"
    
    def get_file_extension(self):
        """קבלת סיומת הקובץ"""
        return self.original_filename.rsplit('.', 1)[1].lower() if '.' in self.original_filename else ''

class SystemSettings(db.Model):
    """הגדרות מערכת כלליות"""
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text)
    description = db.Column(db.String(300))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# פונקציות עזר
def get_next_tenant_id():
    """קבלת מספר דייר הבא"""
    max_id = db.session.query(db.func.max(Project.tenant_id)).scalar()
    return (max_id or 0) + 1

def get_project_by_tenant_id(tenant_id):
    """קבלת פרויקט לפי מספר דייר"""
    return Project.query.filter_by(tenant_id=tenant_id).first()

def get_contractor_projects(contractor_id):
    """קבלת כל הפרויקטים של קבלן"""
    return Project.query.filter_by(contractor_id=contractor_id, is_active=True).all()