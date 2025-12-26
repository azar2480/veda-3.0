from fastapi import FastAPI, HTTPException, Request, Query, Form, UploadFile, File, Depends
from pydantic import BaseModel
from typing import List, Optional
import json

app = FastAPI()

# Mock data
mock_documents = [
    {
        "id": 1,
        "file_name": "sample_doc1.pdf",
        "original_file_name": "original_doc1.pdf",
        "file_extension": "pdf",
        "status": "embedded"
    },
    {
        "id": 2,
        "file_name": "sample_doc2.txt",
        "original_file_name": "original_doc2.txt",
        "file_extension": "txt",
        "status": "embedded"
    }
]

mock_projects = [
    {
        "project_id": 1,
        "project_name": "Mock Project 1",
        "owner_id": 1,
        "is_public": True,
        "is_deleted": False,
        "summary_created": True,
        "is_approved": True
    },
    {
        "project_id": 2,
        "project_name": "Mock Project 2",
        "owner_id": 2,
        "is_public": False,
        "is_deleted": False,
        "summary_created": True,
        "is_approved": True
    }
]

mock_users = [
    {"id": 1, "user_name": "user1", "email": "user1@example.com", "role": "User"},
    {"id": 2, "user_name": "admin", "email": "admin@example.com", "role": "Admin"}
]

mock_roles = [
    {"id": 1, "role_name": "User"},
    {"id": 2, "role_name": "Domain Expert"}
]

# Mock authentication
def mock_get_current_user(request: Request):
    return {"user_id": 1}

# Models
class DocumentResponse(BaseModel):
    success: bool
    documents: List[dict]

class ProjectCreateRequest(BaseModel):
    project_name: str
    owner_id: int
    is_public: bool
    files: List[dict]

class UpdateRoleRequest(BaseModel):
    id: int
    role: str
    assigned_by_id: Optional[int] = None

# Endpoints
@app.post("/projects/{project_id}/approve")
def api_approve_project_mock(project_id: int, status: int = 0, current_user: dict = Depends(mock_get_current_user)):
    return {"success": True, "message": "Project approved"}

@app.post("/projects/{project_id}/public")
def api_change_project_public_status_mock(project_id: int, is_public: bool):
    return {"success": True, "message": "Public status changed"}

@app.delete("/projects/{project_id}")
def api_delete_project_mock(project_id: int, request: Request):
    return {"success": True, "message": "Project deleted"}

@app.post("/projects/{project_id}/assign-users")
def api_assign_users_to_project_mock(project_id: int, data: dict):
    return {"success": True, "message": "Users assigned"}

@app.get("/projects/{project_id}/assigned-users")
def api_get_assigned_users_mock(project_id: int):
    return {"success": True, "users": mock_users}

@app.post("/projects/create")
async def create_project_api_mock(
    project_name: str = Form(...),
    owner_id: int = Form(...),
    is_public: bool = Form(...),
    files: List[UploadFile] = File(...)
):
    return {"success": True, "project_id": 1, "message": "Project created"}

@app.get("/projects")
def list_projects_mock(request: Request, for_chat: bool = Query(False)):
    return mock_projects

@app.get("/projects/{project_id}")
def get_project_mock(project_id: int):
    project = next((p for p in mock_projects if p["project_id"] == project_id), None)
    if project:
        return {"success": True, "project": project}
    return {"success": False, "error": "Project not found"}

@app.get("/projects/assigned")
def get_assigned_projects_mock(user_id: int = None):
    return {"success": True, "projects": mock_projects}

@app.get("/projects/{project_id}/documents")
def get_project_documents_mock(project_id: int):
    return DocumentResponse(success=True, documents=mock_documents)

@app.put("/projects/{project_id}")
async def update_project_api_mock(
    project_id: int,
    project_name: str = Form(...),
    owner_id: int = Form(...),
    is_public: bool = Form(...),
    existing_files: Optional[List[str]] = Form(None),
    files: Optional[List[UploadFile]] = File(None),
    current_user: dict = Depends(mock_get_current_user)
):
    return {"success": True, "message": "Project updated"}

@app.get("/index-jobs")
def get_index_jobs_mock(user_id: str = Query(...)):
    return {"success": True, "jobs": [{"id": 1, "status": "completed"}]}

@app.get("/auth/roles")
def get_roles_mock():
    return mock_roles

@app.get("/auth/users")
def get_users_mock():
    return {"users": mock_users}

@app.post("/auth/update-role")
def update_role_mock(req: UpdateRoleRequest):
    return {"success": True}

@app.post("/auth/signup")
def signup_mock(user: dict, request: Request):
    return {"success": True, "message": "User signed up"}

@app.post("/auth/login")
def login_mock(user: dict):
    return {"success": True, "access_token": "mock_token", "refresh_token": "mock_refresh"}

@app.get("/auth/crm-login")
def crm_login_mock(email: str = Query(...), password: str = Query(...), user_name: str = Query(...), login_from_crm: str = Query(...)):
    return {"success": True, "access_token": "mock_token"}

@app.post("/auth/refresh")
def refresh_token_mock(request: Request):
    return {"success": True, "access_token": "mock_token"}

@app.post("/auth/resend-verification")
def resend_verification_mock(request: dict):
    return {"success": True}

@app.post("/auth/logout")
def logout_mock():
    return {"success": True}

@app.get("/reports/questions")
def get_reports_questions_mock():
    return {"questions": ["What is AI?", "How does ML work?"]}

@app.get("/summary-reports")
def get_summary_reports_mock():
    return {"reports": [{"id": 1, "summary": "Mock summary"}]}