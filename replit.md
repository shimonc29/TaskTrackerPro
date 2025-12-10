# Overview

This is a Flask-based tenant management system for construction projects in Hebrew. It provides a dual-interface platform where tenants can track their construction progress and submit inquiries, while contractors can manage their projects, update project statuses, and respond to messages. The system now supports multiple contractors managing their own clients and projects.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Template Engine**: Jinja2 with Flask for server-side rendering
- **UI Framework**: Bootstrap 5 RTL (Right-to-Left) for Hebrew language support
- **Icons**: Font Awesome 6.4.0 for consistent iconography
- **Styling**: Custom CSS with RTL support and Hebrew typography
- **JavaScript**: Vanilla JS for basic interactions and form validation

### Backend Architecture
- **Framework**: Flask (Python web framework)
- **Session Management**: Flask sessions with secret key configuration
- **Authentication**: Simple role-based system (tenant/admin)
- **Data Storage**: JSON file-based persistence (data.json)
- **File Storage**: Local file system with organized folder structure
- **Logging**: Python logging module for debugging

## Key Components

### 1. User Management
- **Tenant Interface**: Login with tenant ID, dashboard view, contact form
- **Contractor Interface**: Login with username/password, project management, status updates
- **Super Admin Interface**: Secure login for system administrator, manage all contractors and projects
- **Session Handling**: Role-based access control (tenant/contractor/superadmin)

### 2. Data Models
- **Super Admin**: Username, hashed password (secure authentication)
- **Contractor Structure**: ID, username, password, company name, email, phone, subscription plan, max projects, is_active status
- **Project Structure**: ID, contractor ID, tenant ID, project name, client name, email, phone, address, status, completion date
- **Message System**: Date, content, reply, status tracking
- **Construction Phases**: Customizable Hebrew phases per contractor, with default phases available

### 3. Core Features
- **Progress Tracking**: Visual timeline of construction phases
- **Message System**: Tenant inquiries with admin responses
- **Status Updates**: Real-time project status management
- **Dashboard Analytics**: Summary statistics for administrators
- **Document Management**: File upload/download system for project documents
- **Multi-format Support**: PDF, Word, Excel, PowerPoint, images, and text files

## Data Flow

1. **User Authentication**:
   - Tenants authenticate with numeric ID
   - Contractors authenticate with username/password
   - Session data stored for access control with contractor isolation

2. **Data Persistence**:
   - All data stored in JSON format (data.json)
   - Load/save operations for each request
   - Multi-contractor support with data isolation

3. **Message Flow**:
   - Tenants submit messages through contact form
   - Messages stored with timestamps and status
   - Contractors view and respond to their project messages only

4. **Document Management**:
   - Files uploaded to organized folder structure (static/uploads/tenant_id/)
   - Document metadata stored in JSON with file references
   - Category-based organization (contracts, quotes, approvals, plans, etc.)
   - Download and deletion permissions based on user roles

## External Dependencies

### Frontend Libraries
- **Bootstrap 5 RTL**: CSS framework with Arabic/Hebrew support
- **Font Awesome**: Icon library for UI elements
- **CDN Delivery**: All frontend assets loaded from CDNs

### Backend Dependencies
- **Flask**: Web framework and templating
- **Python Standard Library**: JSON, datetime, logging, os modules
- **Environment Variables**: SESSION_SECRET for security

## Deployment Strategy

### Development Setup
- **Entry Point**: main.py runs Flask development server
- **Configuration**: Debug mode enabled, all interfaces (0.0.0.0:5000)
- **Data Initialization**: Creates default admin user and sample data

### Production Considerations
- **Security**: Environment-based secret key configuration
- **Data Storage**: JSON file system (should migrate to database for production)
- **Static Assets**: Served through Flask (consider CDN for production)
- **Session Security**: Uses Flask's built-in session management

### Key Files Structure
- `app.py`: Main application logic and routes
- `main.py`: Application entry point
- `data.json`: JSON-based data storage
- `templates/`: HTML templates with Hebrew RTL support
- `static/`: CSS and JavaScript assets

### Notable Design Decisions
1. **JSON Storage**: Chosen for MVP simplicity over database complexity
2. **Hebrew RTL**: Bootstrap RTL and custom CSS for proper Hebrew display
3. **Simple Authentication**: Basic ID-based system for rapid prototyping
4. **Server-Side Rendering**: Flask templates for better SEO and simplicity
5. **Flat File Structure**: Minimal complexity for easy deployment and maintenance

The system is designed as an MVP with focus on core functionality rather than scalability, making it suitable for small-scale construction project management.

## Recent Changes (December 2025)

### Secure Tenant Authentication Added
- **Three-Factor Login**: Tenants now authenticate with email + password + tenant_id (previously only tenant_id)
- **Password Hashing**: All tenant passwords stored with werkzeug security hashing
- **Temporary Passwords**: Automatic secure temp password generation when contractor adds new project
- **First Login Enforcement**: Tenants must change password on first login (must_change_password flag enforced on all tenant routes)
- **Password Reset**: Contractors can reset tenant passwords from project detail page
- **Login Template Updated**: New secure login form at /tenant/login with all 3 fields
- **Change Password Page**: New template at /tenant/change-password for first-login password change

### Bulk Operations Added
- **Bulk Import**: Excel (.xlsx/.xls) and CSV file import for adding multiple clients
- **Bulk Update**: Update status or completion dates for multiple selected projects at once
- **Email Integration**: Send emails directly to clients using SendGrid

## Recent Changes (November 2025)

### Super Admin System Added
- **Secure Authentication**: Hashed password storage using werkzeug security
- **System Overview Dashboard**: Statistics on all contractors, projects, and documents
- **Contractor Management**: View, edit, and toggle active status for all contractors
- **Global Project View**: See all projects across all contractors in one place
- **Access Control**: Separate login at /superadmin/login with secure session management
- **Access URL**: Navigate to `/superadmin/login` to access the admin panel
- **Note**: Super admin credentials are stored securely in data.json with hashed password

### Document Management System Added (July 2025)
- **File Upload/Download**: Support for multiple file formats (PDF, Word, Excel, PowerPoint, images, text)
- **Category Organization**: Documents categorized as contracts, quotes, approvals, plans, or other
- **Permission System**: Role-based access control for file operations
- **Storage Structure**: Organized folder hierarchy by tenant/project ID
- **UI Integration**: Document access from both tenant and contractor dashboards
- **File Management**: Secure filename handling and size limitations (16MB max)

### Navigation Improvements
- **Homepage Enhancement**: Clear entry points for contractors and clients
- **Registration System**: Streamlined contractor registration process
- **Document Access**: Quick access buttons in project dashboards
- **Dashboard Statistics**: Document count display alongside message counts

## Data Storage Location

All data is stored in `data.json` file which contains:
- Super admin credentials (hashed password)
- All contractors information
- All projects and their details
- All messages between contractors and clients
- Document metadata (actual files in `/static/uploads/`)