from typing import List
import json
import threading
from project_api import create_project_with_documents, update_project_with_documents, delete_project_by_id, approve_project, change_project_public_status, assign_users_to_project
import database

from pydantic import BaseModel
from qdrant_client.http.models import Filter, FieldCondition, MatchValue

# Get all users with roles
from fastapi import Request
from auth.db import get_all_users_with_roles, update_user_role, store_refresh_token, validate_refresh_token, revoke_refresh_tokens
import mysql.connector
from config import MYSQL_CONNECTION
import re
from string import capwords
from time import time
from datetime import datetime, timedelta
from http.client import responses
from logging import Logger
import logging.handlers
from os import write
from re import *
from fastapi import FastAPI, Request, HTTPException, Query
from pydantic import BaseModel
from qdrant_client import QdrantClient
from apscheduler.schedulers.background import BackgroundScheduler
import config
import llama_service
import qdrant_opration as qo
import database as db
from config import  QDRANT_COLLECTION_NAME
from openai.types.chat import ChatCompletionUserMessageParam
from openai.types.chat import ChatCompletionSystemMessageParam
from openai.types.chat import ChatCompletionMessageParam
from fastapi.middleware.cors import CORSMiddleware
import gpt_operations as gpt_op
from openai import OpenAI
import background_worker as bw
import logger
from tabulate import tabulate
import  database as db
import tiktoken
from Models.models import SearchRequest, SearchResponse, FeedbackRequest
from auth.models import UserSignupRequest, UserLoginRequest, UserResponse, UserForgotPasswordRequest, UserResetPasswordRequest, UserResendVerificationRequest
from auth.db import create_user, authenticate_user
from auth.jwt_utils import create_access_token, decode_access_token, create_refresh_token, verify_refresh_token
from auth.crypto_utils import decrypt
import database as db
#from llama_index.agent.openai import OpenAIToolAgent
from llama_index.core.tools import QueryEngineTool, FunctionTool
from llama_index.core.indices.query.query_transform.base import (
            HyDEQueryTransform,
            )
from llama_index.core.query_engine import TransformQueryEngine
            

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",          # Development
        "http://localhost:5175",          # Development
        "https://antragpt.tallywalas.com", # Production HTTPS
        "http://antragpt.tallywalas.com",  # Production HTTP
        "http://localhost",                # Local testing
    ],
    allow_credentials=True,
    allow_methods=["*"],  # Allows all HTTP methods (GET, POST, etc.)
    allow_headers=["*"],  # Allows all headers
)

from stream_api import router as stream_router
app.include_router(stream_router)
# print("pending document called")
# bw.process_pending_documents()

from fastapi import Depends

def get_current_user(request: Request):
    token = request.headers.get("Authorization")
    if not token or not token.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token required")
    token = token.split(" ")[1]
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    return payload

#=======================================================================
#============================ User Management APIs =====================
#=======================================================================


# Project creation request model
class ProjectCreateRequest(BaseModel):
    project_name: str
    owner_id: int
    is_public: bool
    files: List[dict]  # Each dict: {name, original_name, extension, hash}


# Create a new project with documents, files uploaded and hash calculated in backend
from fastapi import UploadFile, File, Form
import hashlib

@app.post("/projects/{project_id}/approve")
def api_approve_project(project_id: int, status: int = 0, current_user: dict = Depends(get_current_user)):
    user_id = current_user['user_id']
    
    # Check if user is admin
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT u.id FROM users u
        JOIN user_role_assignments ura ON u.id = ura.user_id
        JOIN user_roles ur ON ura.role_id = ur.id
        WHERE ur.role_name = 'Admin' AND u.id = %s
    """, (user_id,))
    is_admin = cursor.fetchone()
    cursor.close()
    conn.close()
    if not is_admin:
        return {"success": False, "error": "Only admins can approve or unapprove projects."}
    
    # Check if has running jobs
    jobs = database.fetch_index_jobs_for_project(project_id)
    has_running = any(job['status'] == 'processing' for job in jobs)
    if has_running:
        return {"success": False, "error": "Cannot change approval status while index jobs are running"}
    
    success = approve_project(project_id, status)
    if success:
        return {"success": True, "message": f"Project {project_id} approval status updated to {status}."}
    else:
        return {"success": False, "error": f"Failed to update approval status for project {project_id}."}

# Change is_public status endpoint
@app.post("/projects/{project_id}/public")
def api_change_project_public_status(project_id: int, is_public: bool):
    print(f"[api_change_project_public_status] Request to change is_public for project_id={project_id} to {is_public}")
    success = change_project_public_status(project_id, is_public)
    if success:
        return {"success": True, "message": f"Project {project_id} public status updated."}
    else:
        return {"success": False, "error": f"Failed to update public status for project {project_id}."}


# Delete project by ID API
@app.delete("/projects/{project_id}")
def api_delete_project(project_id: int, request: Request):
    print(f"[api_delete_project] Request to delete project_id={project_id}")
    
    # Get user_id from JWT token
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return {"success": False, "error": "Authorization token required"}
    
    token = auth_header.split(' ')[1]
    from auth.jwt_utils import decode_access_token
    payload = decode_access_token(token)
    if not payload or 'user_id' not in payload:
        return {"success": False, "error": "Invalid token"}
    
    user_id = payload['user_id']
    
    # Check if has running jobs
    jobs = database.fetch_index_jobs_for_project(project_id)
    has_running = any(job['status'] == 'processing' for job in jobs)
    if has_running:
        return {"success": False, "error": "Cannot delete project while index jobs are running"}
    
    # Check ownership
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT owner_id FROM Projects WHERE project_id = %s", (project_id,))
    project = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not project:
        return {"success": False, "error": "Project not found"}
    
    if project['owner_id'] != user_id:
        return {"success": False, "error": "You can only delete your own projects"}
    
    success = delete_project_by_id(project_id)
    if success:
        return {"success": True, "message": f"Project {project_id} deleted."}
    else:
        return {"success": False, "error": f"Failed to delete project {project_id}."}


# Assign users to project API
@app.post("/projects/{project_id}/assign-users")
def api_assign_users_to_project(project_id: int, data: dict):
    user_ids = data.get("user_ids", [])
    assigned_by = data.get("assigned_by")
    if not user_ids or not assigned_by:
        return {"success": False, "error": "user_ids and assigned_by are required"}
    
    success = assign_users_to_project(project_id, user_ids, assigned_by)
    if success:
        return {"success": True, "message": f"Users assigned to project {project_id}."}
    else:
        return {"success": False, "error": f"Failed to assign users to project {project_id}."}


# Get assigned users for a project
@app.get("/projects/{project_id}/assigned-users")
def api_get_assigned_users(project_id: int):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT user_id FROM project_users WHERE project_id = %s", (project_id,))
        assigned_users = cursor.fetchall()
        user_ids = [row['user_id'] for row in assigned_users]
        return {"success": True, "assigned_users": user_ids}
    except Exception as e:
        print(f"Error fetching assigned users: {e}")
        return {"success": False, "error": "Failed to fetch assigned users"}
    finally:
        cursor.close()
        conn.close()


@app.post("/projects/create")
async def create_project_api(
    project_name: str = Form(...),
    owner_id: int = Form(...),
    is_public: bool = Form(...),
    files: List[UploadFile] = File(...)
):
    print(f"[API LOG] Received create_project_api request:")
    print(f"  project_name: {project_name}")
    print(f"  owner_id: {owner_id}")
    print(f"  is_public: {is_public}")
    print(f"  files: {[file.filename for file in files] if files else []}")
    # Validation
    errors = []
    if not project_name or not project_name.strip():
        errors.append("Project name is required.")
    if not isinstance(owner_id, int):
        errors.append("Owner ID must be an integer.")
    if not files or len(files) == 0:
        errors.append("At least one file must be uploaded.")
    if errors:
        print(f"[API LOG] Validation errors: {errors}")
        return {"success": False, "error": "Validation failed.", "details": errors}

    file_infos = []
    for file in files:
        content = await file.read()
        file_hash = hashlib.sha256(content).hexdigest()
        print(f"[API LOG] Processing file: {file.filename}, hash={file_hash}")
        file_infos.append({
            "name": file.filename,
            "original_name": file.filename,
            "extension": file.filename.split('.')[-1],
            "hash": file_hash,
            "content": content  # If you need to store or process file content
        })
    print(f"[API LOG] Calling create_project_with_documents...")
    try:
        project_id = create_project_with_documents(
            project_name,
            owner_id,
            is_public,
            file_infos
        )
        print(f"[API LOG] create_project_with_documents returned project_id: {project_id}")
    except Exception as e:
        print(f"[API LOG] Exception during project creation: {e}")
        return {"success": False, "error": str(e)}
    if project_id:
        print(f"[API LOG] Project created successfully. ID={project_id}")
        return {"success": True, "project_id": project_id}
    else:
        print(f"[API LOG] Project creation failed.")
        return {"success": False, "error": "Failed to create project."}

# List all projects (public projects visible to all, private only to assigned users)
@app.get("/projects")
def list_projects(request: Request, for_chat: bool = Query(False)):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    
    # Get user_id from JWT token if provided
    user_id = None
    auth_header = request.headers.get('Authorization')
    if auth_header and auth_header.startswith('Bearer '):
        token = auth_header.split(' ')[1]
        from auth.jwt_utils import decode_access_token
        payload = decode_access_token(token)
        if payload and 'user_id' in payload:
            user_id = payload['user_id']
    
    summary_filter = " AND p.summary_created = 1 AND p.is_approved = 1" if for_chat else ""
    
    if user_id:
        # If user is authenticated, get all public projects + private projects assigned to user
        cursor.execute(f"""
            SELECT DISTINCT p.* FROM Projects p 
            LEFT JOIN project_users pu ON p.project_id = pu.project_id 
            WHERE p.is_deleted = 0 AND (p.is_public = 1 OR pu.user_id = %s){summary_filter}
        """, (user_id,))
    else:
        # If not authenticated, only get public projects
        if summary_filter:
            cursor.execute(f"SELECT * FROM Projects p WHERE p.is_deleted = 0 AND p.is_public = 1 AND p.summary_created = 1 AND p.is_approved = 1")
        else:
            cursor.execute(f"SELECT * FROM Projects WHERE is_deleted = 0 AND is_public = 1")
    
    projects = cursor.fetchall()
    cursor.close()
    conn.close()
    return projects


@app.get("/projects/{project_id}")
def get_project(project_id: int):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM Projects WHERE project_id = %s AND is_deleted = 0", (project_id,))
        project = cursor.fetchone()
        if project:
            return {"success": True, "project": project}
        else:
            return {"success": False, "error": "Project not found"}
    except Exception as e:
        print(f"Error fetching project {project_id}: {e}")
        return {"success": False, "error": "Failed to fetch project"}
    finally:
        cursor.close()
        conn.close()


# Get projects assigned to a user
@app.get("/projects/assigned")
def get_assigned_projects(user_id: int = None):
    if not user_id:
        return {"success": False, "error": "user_id is required"}
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT p.* FROM Projects p 
            JOIN project_users pu ON p.project_id = pu.project_id 
            WHERE pu.user_id = %s AND p.is_deleted = 0
        """, (user_id,))
        projects = cursor.fetchall()
        return {"success": True, "projects": projects}
    except Exception as e:
        print(f"Error fetching assigned projects: {e}")
        return {"success": False, "error": "Failed to fetch projects"}
    finally:
        cursor.close()
        conn.close()


@app.get("/projects/{project_id}/documents")
def get_project_documents(project_id: int):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, file_name, original_file_name, file_extension, status FROM documents WHERE project_id = %s AND status NOT IN ('deleted', 'delete_requested','rejected')", (project_id,))
        documents = cursor.fetchall()
        # Removed verbose document print logging
        return {"success": True, "documents": documents}
    except Exception as e:
        print(f"Error fetching documents: {e}")
        return {"success": False, "error": "Failed to fetch documents"}
    finally:
        cursor.close()
        conn.close()


@app.put("/projects/{project_id}")
async def update_project_api(
    project_id: int,
    project_name: str = Form(...),
    owner_id: int = Form(...),
    is_public: bool = Form(...),
    existing_files: List[str] = Form(None),  # JSON strings of {id, name}
    files: List[UploadFile] = File(None),
    current_user: dict = Depends(get_current_user)
):
    print(f"[update_project_api] Received request: project_id={project_id}, project_name={project_name}, owner_id={owner_id}, is_public={is_public}, existing_files={existing_files}, files={len(files) if files else 0}")
    
    user_id = current_user['user_id']
    
    # Check if user exists
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if not user:
        return {"success": False, "error": "User not found"}
    
    # Check if has running jobs
    jobs = database.fetch_index_jobs_for_project(project_id)
    has_running = any(job['status'] not in ('embedded', 'failed', 'completed') for job in jobs)
    if has_running:
        return {"success": False, "error": "Cannot edit project while index jobs are not embedded, failed, or completed"}
    
    # Check ownership
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT owner_id FROM Projects WHERE project_id = %s", (project_id,))
        project = cursor.fetchone()
        if not project or project['owner_id'] != owner_id:
            return {"success": False, "error": "You can only edit your own projects"}
    finally:
        cursor.close()
        conn.close()

    # Parse existing files
    keep_files = []
    if existing_files:
        for ef in existing_files:
            try:
                keep_files.append(json.loads(ef))
            except:
                pass
    
    # Mark removed files as delete_requested
    keep_ids = [f['id'] for f in keep_files if 'id' in f]
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    if keep_ids:
        cursor.execute("UPDATE documents SET status = 'delete_requested' WHERE project_id = %s AND id NOT IN (%s) AND status NOT IN ('deleted', 'delete_requested','rejected')" % (project_id, ','.join(['%s'] * len(keep_ids))), keep_ids)
    else:
        cursor.execute("UPDATE documents SET status = 'delete_requested' WHERE project_id = %s AND status NOT IN ('deleted', 'delete_requested','rejected')", (project_id,))
    conn.commit()
    conn.close()

    file_infos = []
    if files:
        for file in files:
            content = await file.read()
            file_hash = hashlib.sha256(content).hexdigest()
            print(f"[update_project_api] Processing new file: {file.filename}, hash={file_hash}")
            file_infos.append({
                "name": file.filename,
                "original_name": file.filename,
                "extension": file.filename.split('.')[-1],
                "hash": file_hash,
                "content": content
            })
    
    # Check for duplicates in new files
    if file_infos:
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor()
        for info in file_infos:
            cursor.execute("SELECT 1 FROM documents WHERE project_id = %s AND file_hash = %s AND status NOT IN ('deleted', 'delete_requested','rejected')", (project_id, info['hash']))
            if cursor.fetchone():
                conn.close()
                return {"success": False, "error": f"File {info['name']} already exists in the project."}
        conn.close()

    result = update_project_with_documents(project_id, project_name, is_public, keep_files, file_infos)
    if result["success"]:
        print(f"[update_project_api] Project updated successfully. ID={project_id}")
        return {"success": True, "project_id": project_id, "skipped_files": result["skipped_files"]}
    else:
        print(f"[update_project_api] Project update failed: {result['error']}")
        return {"success": False, "error": result["error"]}


@app.get("/index-jobs")
def get_index_jobs(user_id: str = Query(...)):
    try:
        if user_id.lower() == 'nan':
            return {"success": False, "error": "Invalid user_id"}
        user_id_int = int(user_id)
        jobs = database.fetch_index_jobs_for_user(user_id_int)
        print(f"[get_index_jobs] Fetched {len(jobs)} jobs for user_id={user_id_int}")
        return {"success": True, "jobs": jobs}
    except ValueError:
        return {"success": False, "error": "user_id must be a valid integer"}
    except Exception as e:
        print(f"Error fetching index jobs: {e}")
        return {"success": False, "error": str(e)}


# Get all roles for dropdown
@app.get("/auth/roles")
def get_roles():
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, role_name FROM user_roles WHERE role_name IN (%s, %s)", ("Domain Expert", "User"))
    roles = cursor.fetchall()
    cursor.close()
    conn.close()
    return roles

@app.get("/auth/users")
def get_users():
    return get_all_users_with_roles()

# Update user role
from pydantic import BaseModel
class UpdateRoleRequest(BaseModel):
    id: int
    role: str
    assigned_by_id: int = None

@app.post("/auth/update-role")
def update_role(req: UpdateRoleRequest):
    if not req.role or req.role == 'NA':
        return {"error": "No valid role provided"}
    # Find role_id from role name

    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id FROM user_roles WHERE role_name=%s", (req.role,))
    role_row = cursor.fetchone()
    cursor.close()
    conn.close()
    if not role_row:
        return {"error": "Role not found"}
    success = update_user_role(req.id, role_row['id'], req.assigned_by_id)
    return {"success": success}

# ===================== User Signup/Login APIs =====================
@app.post("/auth/signup")
def signup(user: UserSignupRequest, request: Request):
    
    print(f"[signup] Received user data: user_name={user.user_name}, email={user.email}, password length={len(user.password)}")
    from auth.db import is_email_account_exist, is_email_verified, get_user_id_by_email, send_email_verification_email
    
    root_url = "https://antragpt.tallywalas.com"
    print(f"[signup] Root URL: {root_url}")
    
    is_email_exist = is_email_account_exist(user.email)
    if is_email_exist:
        if not is_email_verified(user.email):
            user_id = get_user_id_by_email(user.email)
            if user_id > 0:
                is_email_sent = send_email_verification_email(user_id, user.email, root_url)
                if is_email_sent:
                    raise HTTPException(status_code=400, detail="Account exists but not verified. Verification email sent.")
                else:
                    raise HTTPException(status_code=500, detail="Failed to send verification email.")
        else:
            raise HTTPException(status_code=400, detail="Account already exists with this email.")
    
    # Create user
    user_id = create_user(user.user_name, user.email, user.password)
    if not user_id:
        raise HTTPException(status_code=500, detail="User creation failed.")
    
    # Send verification email
    print(f"[signup] Sending verification email with root_url: {root_url}")
    is_email_sent = send_email_verification_email(user_id, user.email, root_url)
    if not is_email_sent:
        raise HTTPException(status_code=500, detail="User created but failed to send verification email.")
    
    # Fetch user for response
    db_user = authenticate_user(user.email, user.password)
    return db_user

@app.post("/auth/login")
def login(user: UserLoginRequest):
    logger.log_info(f"Login request received for email: {user.email}")
    db_user = authenticate_user(user.email, user.password)
    if not db_user:
        logger.log_info(f"Login failed - invalid credentials for email: {user.email}")
        raise HTTPException(status_code=401, detail="Invalid credentials or inactive account.")
    if not db_user.get("is_email_verified"):
        logger.log_info(f"Login failed - email not verified for user: {user.email}")
        raise HTTPException(status_code=403, detail="Please verify your email before logging in.")
    
    logger.log_info(f"Login successful for user: {user.email}, user_id: {db_user['id']}")
    token_data = {"user_id": db_user["id"], "email": db_user["email"], "role_id": db_user.get("role_id")}
    
    # Shorten access token to 60 minutes for all users
    access_expires = timedelta(minutes=60)
    access_token = create_access_token(token_data, access_expires)
    
    response = {"user": db_user, "access_token": access_token, "token_type": "bearer"}
    
    if user.remember_me:
        # Issue refresh token for 30 days
        refresh_expires = timedelta(days=30)
        refresh_token = create_refresh_token(token_data, refresh_expires)
        store_refresh_token(db_user["id"], refresh_token, datetime.utcnow() + refresh_expires)
        response["refresh_token"] = refresh_token  # Send to client (store securely)
    
    return response

@app.get("/auth/crm-login")
def crm_login(email: str = Query(...), password: str = Query(...), user_name: str = Query(...), login_from_crm: str = Query(...)):
    # Strip whitespace from parameters
    email = email.strip()
    password = password.strip()
    user_name = user_name.strip()
    login_from_crm = login_from_crm.strip()
    logger.log_info(f"CRM login request received for email: {email}, user_name: {user_name}")
    if login_from_crm.lower() != 'true':
        raise HTTPException(status_code=400, detail="Invalid request: login_from_crm must be 'true'")

    # Decrypt password
    try:
        decrypted_password = decrypt(password)
        if not decrypted_password or len(decrypted_password) == 0:
            raise HTTPException(status_code=401, detail="Invalid password decryption.")
    except Exception as e:
        logger.log_info(f"CRM login failed - password decryption error: {e}")
        raise HTTPException(status_code=401, detail="Invalid password.")

    # Check if user exists
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, is_active FROM users WHERE email = %s", (email,))
    existing_user = cursor.fetchone()
    cursor.close()
    conn.close()


    if existing_user:
        if existing_user['is_active'] == 1:
            # Get user data by email
            conn = mysql.connector.connect(**MYSQL_CONNECTION)
            cursor = conn.cursor(dictionary=True)
            cursor.execute('''
                SELECT u.*, ur.role_name as role, ur.id as role_id
                FROM users u
                LEFT JOIN user_role_assignments ura ON u.id = ura.user_id 
                LEFT JOIN user_roles ur ON ura.role_id = ur.id
                WHERE u.email = %s AND u.is_active = b'1'
            ''', (email,))
            db_user = cursor.fetchone()
            cursor.close()
            conn.close()
            if not db_user:
                raise HTTPException(status_code=500, detail="User data retrieval failed.")
        else:
            raise HTTPException(status_code=403, detail="Account is inactive.")
    else:
        # Create new user
        user_id = create_user(user_name, email, decrypted_password)
        if not user_id:
            raise HTTPException(status_code=500, detail="User creation failed.")
        # Fetch the created user
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        db_user = cursor.fetchone()
        cursor.close()
        conn.close()
        if not db_user:
            raise HTTPException(status_code=500, detail="User creation verification failed.")

    logger.log_info(f"CRM login successful for user: {email}, user_id: {db_user['id']}")
    token_data = {"user_id": db_user["id"], "email": db_user["email"], "role_id": db_user.get("role_id")}

    # Long-lived access token for CRM login (30 days)
    access_expires = timedelta(days=30)
    access_token = create_access_token(token_data, access_expires)

    response = {"user": db_user, "access_token": access_token, "token_type": "bearer"}

    # Issue refresh token for 30 days
    refresh_expires = timedelta(days=30)
    refresh_token = create_refresh_token(token_data, refresh_expires)
    store_refresh_token(db_user["id"], refresh_token, datetime.utcnow() + refresh_expires)
    response["refresh_token"] = refresh_token  # Send to client (store securely)

    return response

@app.post("/auth/refresh")
def refresh_token(request: Request):
    refresh_token = request.headers.get("Authorization")  # Or from body/cookie
    if not refresh_token or not refresh_token.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Refresh token required")
    refresh_token = refresh_token.split(" ")[1]
    
    payload = verify_refresh_token(refresh_token)
    if not payload or "user_id" not in payload:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    
    user_id = payload["user_id"]
    if not validate_refresh_token(user_id, refresh_token):
        raise HTTPException(status_code=401, detail="Refresh token expired or invalid")
    
    # Issue new access token
    token_data = {"user_id": user_id, "email": payload.get("email"), "role_id": payload.get("role_id")}
    access_token = create_access_token(token_data, timedelta(minutes=60))
    
    # Optional: Rotate refresh token for security
    new_refresh_token = create_refresh_token(token_data, timedelta(days=30))
    revoke_refresh_tokens(user_id)  # Revoke old
    store_refresh_token(user_id, new_refresh_token, datetime.utcnow() + timedelta(days=30))
    
    return {"access_token": access_token, "refresh_token": new_refresh_token}

@app.post("/auth/resend-verification")
def resend_verification(request: UserResendVerificationRequest):
    from auth.db import is_email_account_exist, is_email_verified, get_user_id_by_email, send_email_verification_email
    
    # Check if email exists and is not verified
    if not is_email_account_exist(request.email):
        raise HTTPException(status_code=400, detail="No account found with this email address.")
    
    if is_email_verified(request.email):
        raise HTTPException(status_code=400, detail="Email is already verified.")
    
    # Get user ID and resend verification email
    user_id = get_user_id_by_email(request.email)
    if user_id <= 0:
        raise HTTPException(status_code=400, detail="Invalid email address.")
    
    # Send verification email
    root_url = "https://antragpt.tallywalas.com"  # Production URL
    print(f"[resend_verification] Sending verification email with root_url: {root_url}")
    is_email_sent = send_email_verification_email(user_id, request.email, root_url)
    if not is_email_sent:
        raise HTTPException(status_code=500, detail="Failed to send verification email.")
    
    return {"success": True, "message": "Verification email sent successfully."}

@app.post("/auth/logout")
def logout(request: Request):
    token = request.headers.get("Authorization")
    if token and token.startswith("Bearer "):
        payload = decode_access_token(token.split(" ")[1])
        if payload and "user_id" in payload:
            revoke_refresh_tokens(payload["user_id"])
    return {"message": "Logged out"}

@app.get("/reports/questions")
def get_questions_report(current_user: dict = Depends(get_current_user), from_date: str = None, to_date: str = None):
    logger.log_info(f"[REPORTS/QUESTIONS] Request received - user_id: {current_user.get('user_id')}, from_date: {from_date}, to_date: {to_date}")
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    
    # Get user role
    cursor.execute("SELECT ur.role_name FROM user_role_assignments ura JOIN user_roles ur ON ura.role_id = ur.id WHERE ura.user_id = %s", (current_user['user_id'],))
    role_row = cursor.fetchone()
    if not role_row:
        logger.log_info(f"[REPORTS/QUESTIONS] Role not found for user_id: {current_user.get('user_id')}")
        return {"success": False, "error": "Role not found"}
    role = role_row['role_name']
    logger.log_info(f"[REPORTS/QUESTIONS] User role: {role}")
    
    base_query = ""
    where_conditions = []
    params = []
    
    if role == 'Admin':
        base_query = """
            SELECT cm.id, cm.conversation_id, cm.role, cm.content, cm.created_at, c.project_id, c.user_id
            FROM conversation_messages cm
            JOIN conversations c ON cm.conversation_id = c.id
            WHERE cm.role = 'user'
        """
    elif role == 'Domain Expert':
        base_query = """
            SELECT cm.id, cm.conversation_id, cm.role, cm.content, cm.created_at, c.project_id, c.user_id
            FROM conversation_messages cm
            JOIN conversations c ON cm.conversation_id = c.id
            JOIN Projects p ON c.project_id = p.project_id
            WHERE cm.role = 'user' AND p.owner_id = %s
        """
        params.append(current_user['user_id'])
    else:
        return {"success": False, "error": "Unauthorized"}
    
    if from_date:
        where_conditions.append("cm.created_at >= %s")
        params.append(from_date)
    if to_date:
        # Add one day to to_date to make it inclusive
        from datetime import datetime, timedelta
        to_date_end = (datetime.strptime(to_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')
        where_conditions.append("cm.created_at < %s")
        params.append(to_date_end)
    
    if where_conditions:
        query = base_query + " AND " + " AND ".join(where_conditions) + " ORDER BY cm.created_at DESC"
    else:
        query = base_query + " ORDER BY cm.created_at DESC"
    
    logger.log_info(f"[REPORTS/QUESTIONS] Executing query with params: {params}")
    cursor.execute(query, tuple(params))
    messages = cursor.fetchall()
    logger.log_info(f"[REPORTS/QUESTIONS] Found {len(messages)} messages")
    cursor.close()
    conn.close()
    
    # Decrypt content and build response
    results = []
    for msg in messages:
        # Get user_name
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT user_name FROM users WHERE id = %s", (msg['user_id'],))
        user = cursor.fetchone()
        user_name = user['user_name'] if user else 'Unknown'
        
        # Get project_name
        cursor.execute("SELECT project_name FROM Projects WHERE project_id = %s", (msg['project_id'],))
        project = cursor.fetchone()
        project_name = project['project_name'] if project else 'Unknown'
        
        # Get assistant response (next message in conversation)
        answer = None
        cursor.execute("""
            SELECT id, content FROM conversation_messages 
            WHERE conversation_id = %s AND role = 'assistant' AND created_at > %s 
            ORDER BY created_at ASC LIMIT 1
        """, (msg['conversation_id'], msg['created_at']))
        assistant_msg = cursor.fetchone()
        if assistant_msg:
            try:
                answer = decrypt(assistant_msg['content'])
            except Exception as e:
                logger.log_info(f"[REPORTS/QUESTIONS] Failed to decrypt answer: {e}")
                answer = ''
            assistant_message_id = assistant_msg['id']
            feedback = db.get_feedback_for_message(assistant_message_id, msg['user_id'])
        else:
            feedback = None
        
        cursor.close()
        conn.close()
        
        results.append({
            "username": user_name,
            "datetime": msg['created_at'].isoformat(),
            "projectname": project_name,
            "question": decrypt(msg['content']),
            "answer": answer,
            "like_dislike": feedback
        })
    
    logger.log_info(f"[REPORTS/QUESTIONS] Returning {len(results)} processed questions")
    return {"success": True, "questions": results}

@app.get("/summary-reports")
def get_summary_reports(current_user: dict = Depends(get_current_user), user_id: int = None, role_id: int = None, report_type: str = "daily", from_date: str = None, to_date: str = None):
    logger.log_info(f"[SUMMARY-REPORTS] Request received - user_id: {current_user.get('user_id')}, report_type: {report_type}, from_date: {from_date}, to_date: {to_date}")
    
    # Validate report_type
    if report_type not in ["daily", "monthly"]:
        return {"success": False, "error": "Invalid report_type. Must be 'daily' or 'monthly'"}
    
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    
    # Get user role
    cursor.execute("SELECT ur.role_name FROM user_role_assignments ura JOIN user_roles ur ON ura.role_id = ur.id WHERE ura.user_id = %s", (current_user['user_id'],))
    role_row = cursor.fetchone()
    if not role_row:
        logger.log_info(f"[SUMMARY-REPORTS] Role not found for user_id: {current_user.get('user_id')}")
        return {"success": False, "error": "Role not found"}
    role = role_row['role_name']
    logger.log_info(f"[SUMMARY-REPORTS] User role: {role}")
    
    # Build base query for aggregation
    if role == 'Admin':
        base_query = """
            SELECT 
                DATE(cm.created_at) as date,
                c.project_id,
                p.project_name,
                COUNT(DISTINCT cm.id) as total_questions,
                COALESCE(SUM(CASE WHEN f.liked = 1 THEN 1 ELSE 0 END), 0) as total_likes,
                COALESCE(SUM(CASE WHEN f.disliked = 1 THEN 1 ELSE 0 END), 0) as total_dislikes
            FROM conversation_messages cm
            JOIN conversations c ON cm.conversation_id = c.id
            JOIN Projects p ON c.project_id = p.project_id
            LEFT JOIN conversation_messages am ON am.conversation_id = cm.conversation_id 
                AND am.role = 'assistant' 
                AND am.created_at = (
                    SELECT MIN(created_at) FROM conversation_messages cm3 
                    WHERE cm3.conversation_id = cm.conversation_id 
                    AND cm3.role = 'assistant' 
                    AND cm3.created_at > cm.created_at
                )
            LEFT JOIN entry_feedback f ON f.entry_id = am.id AND f.user_id = c.user_id
            WHERE cm.role = 'user'
        """
        group_by = "GROUP BY DATE(cm.created_at), c.project_id, p.project_name"
        order_by = "ORDER BY DATE(cm.created_at) DESC, p.project_name"
    elif role == 'Domain Expert':
        base_query = """
            SELECT 
                DATE(cm.created_at) as date,
                c.project_id,
                p.project_name,
                COUNT(DISTINCT cm.id) as total_questions,
                COALESCE(SUM(CASE WHEN f.liked = 1 THEN 1 ELSE 0 END), 0) as total_likes,
                COALESCE(SUM(CASE WHEN f.disliked = 1 THEN 1 ELSE 0 END), 0) as total_dislikes
            FROM conversation_messages cm
            JOIN conversations c ON cm.conversation_id = c.id
            JOIN Projects p ON c.project_id = p.project_id
            LEFT JOIN conversation_messages am ON am.conversation_id = cm.conversation_id 
                AND am.role = 'assistant' 
                AND am.created_at = (
                    SELECT MIN(created_at) FROM conversation_messages cm3 
                    WHERE cm3.conversation_id = cm.conversation_id 
                    AND cm3.role = 'assistant' 
                    AND cm3.created_at > cm.created_at
                )
            LEFT JOIN entry_feedback f ON f.entry_id = am.id AND f.user_id = c.user_id
            WHERE cm.role = 'user' AND p.owner_id = %s
        """
        group_by = "GROUP BY DATE(cm.created_at), c.project_id, p.project_name"
        order_by = "ORDER BY DATE(cm.created_at) DESC, p.project_name"
    else:
        return {"success": False, "error": "Unauthorized"}
    
    where_conditions = []
    params = []
    
    if role == 'Domain Expert':
        params.append(current_user['user_id'])
    
    if from_date:
        where_conditions.append("cm.created_at >= %s")
        params.append(from_date)
    if to_date:
        # Add one day to to_date to make it inclusive
        from datetime import datetime, timedelta
        to_date_end = (datetime.strptime(to_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')
        where_conditions.append("cm.created_at < %s")
        params.append(to_date_end)
    
    if report_type == "monthly":
        # For monthly reports, modify the query to group by month
        base_query = base_query.replace(
            "DATE(cm.created_at) as date,",
            "YEAR(cm.created_at) as year,\n                MONTH(cm.created_at) as month_num,"
        )
        group_by = "GROUP BY YEAR(cm.created_at), MONTH(cm.created_at), c.project_id, p.project_name"
        order_by = "ORDER BY YEAR(cm.created_at) DESC, MONTH(cm.created_at) DESC, p.project_name"
    
    if where_conditions:
        query = base_query + " AND " + " AND ".join(where_conditions) + " " + group_by + " " + order_by
    else:
        query = base_query + " " + group_by + " " + order_by
    
    logger.log_info(f"[SUMMARY-REPORTS] Executing query with params: {params}")
    print(f"[SUMMARY-REPORTS] SQL: {query}")
    cursor.execute(query, tuple(params))
    results = cursor.fetchall()
    logger.log_info(f"[SUMMARY-REPORTS] Found {len(results)} summary records")
    print(f"[SUMMARY-REPORTS] Found {len(results)} summary records")
    cursor.close()
    conn.close()

    # Format results
    formatted_results = []
    for row in results:
        print(f"[SUMMARY-REPORTS] Row: {row}")
        if report_type == "daily":
            formatted_results.append({
                "date": row['date'].isoformat() if row['date'] else None,
                "project_name": row['project_name'],
                "total_questions": int(row['total_questions']),
                "total_likes": int(row['total_likes']),
                "total_dislikes": int(row['total_dislikes'])
            })
        else:  # monthly
            formatted_results.append({
                "month": row['month'] if 'month' in row else f"{row['year']}-{str(row['month_num']).zfill(2)}",
                "project_name": row['project_name'],
                "total_questions": int(row['total_questions']),
                "total_likes": int(row['total_likes']),
                "total_dislikes": int(row['total_dislikes'])
            })

    logger.log_info(f"[SUMMARY-REPORTS] Returning {len(formatted_results)} summary records")
    print(f"[SUMMARY-REPORTS] Returning {len(formatted_results)} summary records")
    return {"success": True, "reports": formatted_results}

#=======================================================================




#=======================================================================
#============================ End User Management APIs =====================
#=======================================================================



def process_project_summaries():
    try:
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        
        # Find approved projects with summary_created=0
        cursor.execute("SELECT project_id FROM Projects WHERE is_approved = 1 AND summary_created = 0")
        projects = cursor.fetchall()
        if len(projects) > 0:
            print(f"[BACKGROUND] Found {len(projects)} approved projects with summary_created=0")
        
        for proj in projects:
            project_id = proj['project_id']
            print(f"[BACKGROUND] Processing project {project_id} for summaries...")
            
            
            #conn.commit()
            #print(f"[BACKGROUND] Marked project {project_id} as summary_created=1 to prevent retries")
            
            # Check if all documents are embedded
            cursor.execute("SELECT COUNT(*) as total FROM documents WHERE project_id = %s AND status NOT IN ('deleted', 'delete_requested','rejected')", (project_id,))
            total_docs = cursor.fetchone()['total']
            cursor.execute("SELECT COUNT(*) as embedded FROM documents WHERE project_id = %s AND status = 'embedded'", (project_id,))
            embedded_docs = cursor.fetchone()['embedded']
            
            if total_docs == 0:
                print(f"[BACKGROUND] Project {project_id} has no documents, setting summary_created=1")
                cursor.execute("UPDATE Projects SET summary_created = 1 WHERE project_id = %s", (project_id,))
                conn.commit()
                continue
            
            if embedded_docs != total_docs:
                print(f"[BACKGROUND] Project {project_id} has {embedded_docs}/{total_docs} documents embedded, skipping")
                continue
            
            # Update index jobs to completed since all documents are embedded
            cursor.execute("UPDATE index_jobs SET status='completed' WHERE document_id IN (SELECT id FROM documents WHERE project_id = %s AND status NOT IN ('deleted', 'delete_requested'))", (project_id,))

            # Mark as summary_created=1 at start to prevent recursive retries
            cursor.execute("UPDATE Projects SET summary_created = 1 WHERE project_id = %s", (project_id,))
            conn.commit()
            print(f"[BACKGROUND] Index jobs marked as completed for project {project_id}")
            
            #print(f"[BACKGROUND] All documents embedded for project {project_id}, generating summaries...")
            # Set status to project summary pending
            # cursor.execute("UPDATE Projects SET status = 'project summary pending' WHERE project_id = %s", (project_id,))
            # conn.commit()
            
            # # Get all documents
            # cursor.execute("SELECT id FROM documents WHERE project_id = %s AND status NOT IN ('deleted', 'delete_requested')", (project_id,))
            # documents = cursor.fetchall()
            # doc_summaries = []
            # success = True
            # for doc in documents:
            #     doc_id = doc['id']
            #     print(f"[BACKGROUND] Processing document {doc_id}...")
            #     try:
            #         from llama_service import create_update_index_for_document_with_summary
            #         doc_summary = create_update_index_for_document_with_summary(doc_id, project_id)
            #         doc_summaries.append(doc_summary)
            #         print(f"[BACKGROUND] Summary created for document {doc_id}")
            #     except Exception as e:
            #         print(f"[BACKGROUND] Failed to create summary for document {doc_id}: {e}")
            #         success = False
            #         break  # Stop on first failure
            # 
            # if not success or not doc_summaries:
            #     print(f"[BACKGROUND] Summary generation failed for project {project_id}, setting summary_created=1")
            #     cursor.execute("UPDATE Projects SET summary_created = 1 WHERE project_id = %s", (project_id,))
            #     conn.commit()
            #     continue
            
            # Recursive summarization for project
            # # Logic: Combine all document summaries into a single project summary using LISummary
            # print(f"[BACKGROUND] Summarizing {len(doc_summaries)} document summaries into project summary...")
            # try:
            #     from li_summary import LISummary
            #     summarizer = LISummary()
            #     current_summary = "\n".join(doc_summaries)
            #     print(f"[BACKGROUND] Combined document summaries length: {len(current_summary)} chars (~{len(current_summary)//4} tokens)")
            #     final_project_summary = summarizer.summarize(current_summary)
            #     print(f"[BACKGROUND] Final project summary length: {len(final_project_summary)} chars (~{len(final_project_summary)//4} tokens)")
            #     print(f"[BACKGROUND] Summary preview: {final_project_summary[:200]}...")
            #     
            #     # Update project summary and set status to completed
            #     cursor.execute("UPDATE Projects SET summary = %s, summary_created = 1 WHERE project_id = %s", (final_project_summary, project_id))
            #     conn.commit()
            #     print(f"[BACKGROUND] Project summary updated for project {project_id}")
            # except Exception as e:
            #     print(f"[BACKGROUND] Failed to generate project summary for project {project_id}: {e}")
            #     cursor.execute("UPDATE Projects SET summary_created = 1 WHERE project_id = %s", (project_id,))
            #     conn.commit()
            
        cursor.close()
        conn.close()
        if len(projects) > 0:
            print("[BACKGROUND] Summary processing completed")
    except Exception as e:
        print(f"[BACKGROUND] Error in process_project_summaries: {e}")

#background job
def background_job():
    try:
       bw.process_pending_documents()
       bw.process_chunked_documents()
       bw.update_processed_document_status_to_embedded()
       bw.process_delete_request_documents()
       process_project_summaries()
       #bw.process_update_request_documents()
       return  0
    except Exception as ex:
        logger.log("background_job()", ex)
        return  0

scheduler = BackgroundScheduler()
scheduler.add_job(background_job, 'interval', minutes=1)
scheduler.start()

# print("pending document called")
# bw.process_pending_documents()

# Setup clients
qdrant = QdrantClient(host="localhost", port=6333)




#=====================================================================================
#Streaming code section start
#=====================================================================================
from fastapi.responses import StreamingResponse, RedirectResponse
import json
#import llama_service


import asyncio, json, threading, time
from typing import AsyncIterator
_cache_lock = threading.Lock()

def generate_conversation_title(query):
    stop_words = {'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'shall', 'and', 'or', 'but', 'if', 'then', 'else', 'when', 'where', 'why', 'how', 'what', 'which', 'who', 'whom', 'whose', 'that', 'this', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them', 'my', 'your', 'his', 'its', 'our', 'their', 'mine', 'yours', 'hers', 'ours', 'theirs', 'to', 'from', 'in', 'on', 'at', 'by', 'for', 'with', 'about', 'against', 'between', 'into', 'through', 'during', 'before', 'after', 'above', 'below', 'up', 'down', 'in', 'out', 'on', 'off', 'over', 'under', 'again', 'further', 'then', 'once'}
    words = query.split()
    filtered_words = [word for word in words if word.lower() not in stop_words]
    title = ' '.join(filtered_words).title()
    return title[:50] if title else query[:50]





from llama_index.core.chat_engine import CondenseQuestionChatEngine
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.base.llms.types import ChatMessage, MessageRole
from llama_index.core import Settings
from transformers import AutoTokenizer  # If using a specific tokenizer
from llama_index.core.postprocessor import SentenceTransformerRerank
# Assuming these are defined elsewhere: db, llama_service, generate_conversation_title, _cache_lock, SearchRequest

# app = FastAPI()  # Assuming app is defined

# Configure tokenizer and token limits (adjust as per your model)
MAX_TOKENS = 8000  # GPT-4-turbo context window
TOKEN_BUFFER = 5500    # Reserve for query/response
HISTORY_TOKEN_LIMIT = MAX_TOKENS - TOKEN_BUFFER

# Set tokenizer (example for BAAI/bge-large-en-v1.5; adjust if different)
# Settings.tokenizer = AutoTokenizer.from_pretrained("BAAI/bge-large-en-v1.5")


try:
   

    # Configure reranker (same as before)
    reranker = SentenceTransformerRerank(
        model="cross-encoder/ms-marco-MiniLM-L-6-v2",
        top_n=6,
    )


except Exception as e:
    print(f"An error occurred: {str(e)}")


from llama_index.core.chat_engine import ContextChatEngine





from llama_index.core.agent import ReActAgent
from llama_index.agent.openai import OpenAIAgent
from llama_index.core.agent.workflow import AgentWorkflow, AgentInput, AgentOutput, ToolCall, ToolCallResult, AgentStream,FunctionAgent
from llama_index.core.tools import QueryEngineTool
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.llms import ChatMessage, MessageRole

from fastapi.responses import StreamingResponse
from fastapi import Request # Assume Request is imported or defined
import asyncio, threading, json, time







from datetime import datetime
import json
import time
import logging
import asyncio
import threading
from fastapi.responses import Response, StreamingResponse
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from typing import TypedDict, List, Annotated
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, AnyMessage, ToolMessage, ToolCall
import mysql.connector
from qdrant_client.http.models import Filter, FieldCondition, MatchValue
from llama_index.core.query_engine import RetrieverQueryEngine
from datetime import datetime, timedelta
from llama_index.core.tools import FunctionTool









from llama_index.core.workflow import (
    Workflow,
    StartEvent,
    StopEvent,
    step,
    Context,
)
from llama_index.core import Settings
import json
import asyncio






def clean_and_title_case_query(query: str) -> str:
    stop_words = {
        "a", "an", "the", "and", "or", "but", "about", "above", "after", "again", "against",
        "all", "am", "are", "as", "at", "be", "because", "been", "before", "being", "below",
        "between", "both", "by", "could", "did", "do", "does", "doing", "down", "during",
        "each", "few", "for", "from", "further", "had", "has", "have", "having", "he", "her",
        "here", "hers", "herself", "him", "himself", "his", "how", "i", "if", "in", "into",
        "is", "it", "its", "itself", "me", "more", "most", "my", "myself", "no", "nor", "not",
        "of", "off", "on", "once", "only", "other", "our", "ours", "ourselves", "out", "over",
        "own", "same", "she", "should", "so", "some", "such", "than", "that", "their", "theirs",
        "them", "themselves", "then", "there", "these", "they", "this", "those", "through", "to",
        "too", "under", "until", "up", "very", "was", "we", "were", "what", "when", "where",
        "which", "while", "who", "whom", "why", "with", "you", "your", "yours", "yourself", "yourselves"
    }

    # Remove non-word characters and split into words
    words = re.findall(r'\b\w+\b', query.lower())

    # Filter out stop words
    filtered_words = [word for word in words if word not in stop_words]

    # Join and convert to Title Case
    return capwords(' '.join(filtered_words))



@app.post("/fineTuneQuery")
def fine_tune_query(request: SearchRequest):
    try:
        print(f"SearchInDocument = {request.SearchInDocument}")
        doc_description = db.get_document_description(request.SearchInDocument)
        print(f"description {doc_description}")
        if False:
            response =  gpt_op.get_expanded_query_and_title(request.query, doc_description)
        else:
            response = SearchResponse(query= request.query, FineTuneQuery=request.query, chatSessionName=clean_and_title_case_query(request.query))

        return response

    except Exception as ex:
        logger.log("fineTuneQuery()", ex)
        return SearchResponse(
            query=request.query,
            chatSessionName=request.query,
        )


@app.get("/generateChatName/{query}")
def generate_tag_by_query(query:str):
    try:
            print(f"query = {query}")
            return  qo.generate_a_tag(query)
    except Exception as ex:
        logger.log("delete_chunk_vectors_by_id()", ex)
        return  ""

@app.get("/deleteChunkVectorsById/{id}")
def delete_chunk_vectors_by_id(id:int):
    try:
        return  qo.delete_chunk_vectors_by_document_id(id)
    except Exception as ex:
        logger.log("delete_chunk_vectors_by_id()", ex)
        return False

@app.get("/document/hasVectors/{id}")
def delete_chunk_vectors_by_id(id:int):
    try:
        return qo.is_vectors_exist_for_document_id(id)
    except Exception as ex:
        logger.log("delete_chunk_vectors_by_id()", ex)
        return False

@app.get("/getCollectionName")
def get_collection_name():
    try:
        return config.QDRANT_COLLECTION_NAME
    except Exception as ex:
        logger.log("get_collection_name()", ex)
        return  False

@app.get("/deleteCollection")
def delete_collection(name:str):
    try:
        return qo.delete_collection(name)
    except Exception as ex:
        logger.log("delete_collection()", ex)
        return False

@app.get("/createCollection")
def create_collection():
    try:
        return qo.create_collection(QDRANT_COLLECTION_NAME)
    except Exception as ex:
        logger.log("create_collection()", ex)
        return False

@app.get("/conversations")
def get_conversations(user_id: int, project_id: int = None):
    try:
        conversations = db.get_conversations_by_user_and_project(user_id, project_id)
        return {"success": True, "conversations": conversations}
    except Exception as ex:
        logger.log("get_conversations()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/conversation/messages")
def get_conversation_messages(conversation_id: str):
    try:
        messages = db.get_messages_by_conversation(conversation_id)
        return {"success": True, "messages": messages}
    except Exception as ex:
        logger.log("get_conversation_messages()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/conversations/{conversation_id}/last-ai-message-id")
def get_last_ai_message_id(conversation_id: str):
    try:
        message_id = db.get_last_ai_message_id(conversation_id)
        if message_id:
            return {"success": True, "message_id": message_id}
        else:
            return {"success": False, "message": "No AI message found"}
    except Exception as ex:
        logger.log("get_last_ai_message_id()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/feedback/{message_id}")
def get_feedback_for_message(message_id: int, user_id: int):
    try:
        feedback = db.get_feedback_for_message(message_id, user_id)
        if feedback:
            return {"success": True, "liked": feedback['liked'], "disliked": feedback['disliked']}
        else:
            return {"success": True, "liked": False, "disliked": False}
    except Exception as ex:
        logger.log("get_feedback_for_message()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/conversations/{conversation_id}/feedbacks")
def get_feedbacks_for_conversation(conversation_id: str, user_id: int):
    try:
        feedbacks = db.get_feedbacks_for_conversation(conversation_id, user_id)
        return {"success": True, "feedbacks": feedbacks}
    except Exception as ex:
        logger.log("get_feedbacks_for_conversation()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: str):
    try:
        messages = db.get_messages_by_conversation(conversation_id)
        return {"success": True, "messages": messages}
    except Exception as ex:
        logger.log("get_conversation_messages()", ex)
        return {"success": False, "message": str(ex)}

@app.post("/feedback")
async def submit_feedback(request: FeedbackRequest):
    print(f"Received feedback request: {request}")
    try:
        db.insert_or_update_feedback(request.entry_id, request.user_id, request.project_id, request.liked, request.disliked, request.question, request.dislike_reason)
        return {"success": True}
    except Exception as ex:
        logger.log("submit_feedback()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/feedback-reports")
def get_feedback_reports(user_id: int, role_id: int, from_date: str = None, to_date: str = None, only_disliked: bool = False):
    try:
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        if role_id == 2:  # Admin
            base_query = """
                SELECT f.feedback_id, f.project_id, p.project_name, u.user_name, f.liked, f.disliked, f.question, f.dislike_reason, f.remark, f.created_at, cm.content as answer, f.status, f.assigned_to, au.user_name as assigned_user_name
                FROM entry_feedback f
                JOIN Projects p ON f.project_id = p.project_id
                LEFT JOIN users u ON f.user_id = u.id
                LEFT JOIN conversation_messages cm ON cm.id = f.entry_id AND cm.role = 'assistant'
                LEFT JOIN users au ON f.assigned_to = au.id
            """
            where_conditions = []
            params = []
            
            if only_disliked:
                where_conditions.append("f.disliked = 1")
            
            if from_date:
                where_conditions.append("f.created_at >= %s")
                params.append(from_date)
            if to_date:
                # Add one day to to_date to make it inclusive
                to_date_end = (datetime.strptime(to_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')
                where_conditions.append("f.created_at < %s")
                params.append(to_date_end)
            
            if where_conditions:
                query = base_query + " WHERE " + " AND ".join(where_conditions) + " ORDER BY f.created_at DESC"
            else:
                query = base_query + " ORDER BY f.created_at DESC"
                
            cursor.execute(query, params)
        else:  # Domain Expert
            base_query = """
                SELECT f.feedback_id, f.project_id, p.project_name, u.user_name, f.liked, f.disliked, f.question, f.dislike_reason, f.remark, f.created_at, cm.content as answer, f.status, f.assigned_to, au.user_name as assigned_user_name
                FROM entry_feedback f
                JOIN Projects p ON f.project_id = p.project_id
                LEFT JOIN users u ON f.user_id = u.id
                LEFT JOIN conversation_messages cm ON cm.id = f.entry_id AND cm.role = 'assistant'
                LEFT JOIN users au ON f.assigned_to = au.id
            """
            where_conditions = ["p.owner_id = %s"]
            params = [user_id]
            
            if only_disliked:
                where_conditions.append("f.disliked = 1")
            
            if from_date:
                where_conditions.append("f.created_at >= %s")
                params.append(from_date)
            if to_date:
                # Add one day to to_date to make it inclusive
                to_date_end = (datetime.strptime(to_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')
                where_conditions.append("f.created_at < %s")
                params.append(to_date_end)
            
            query = base_query + " WHERE " + " AND ".join(where_conditions) + " ORDER BY f.created_at DESC"
            cursor.execute(query, params)
        feedbacks = cursor.fetchall()
        cursor.close()
        conn.close()
        
        # Decrypt the answers
        for feedback in feedbacks:
            if feedback['answer']:
                try:
                    feedback['answer'] = decrypt(feedback['answer'])
                except Exception as e:
                    print(f"Failed to decrypt answer for feedback: {e}")
                    feedback['answer'] = ''  # Return empty if decryption fails
        
        return {"success": True, "feedbacks": feedbacks}
    except Exception as ex:
        logger.log("get_feedback_reports()", ex)
        return {"success": False, "message": str(ex)}

from fastapi import Body
from pydantic import BaseModel


class UpdateFeedbackRequest(BaseModel):
    status: str = None
    assigned_to: int = None
    remark: str = None

@app.put("/feedback/{feedback_id}")
def update_feedback(feedback_id: int, request: UpdateFeedbackRequest = Body(...), current_user: dict = Depends(get_current_user)):
    try:
        status = request.status
        assigned_to = request.assigned_to
        remark = request.remark
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor()
        updates = []
        params = []
        insert_history = False
        changed_by = current_user['user_id'] if current_user and 'user_id' in current_user else None
        # Track if assignment or status is being changed
        if status is not None:
            updates.append("status = %s")
            params.append(status)
            insert_history = True
        if assigned_to is not None:
            updates.append("assigned_to = %s")
            params.append(assigned_to)
            insert_history = True
        if remark is not None:
            updates.append("remark = %s")
            params.append(remark)
        if updates:
            query = f"UPDATE entry_feedback SET {', '.join(updates)} WHERE feedback_id = %s"
            params.append(feedback_id)
            logger.log_info(f"[update_feedback] SQL: {query}")
            logger.log_info(f"[update_feedback] Params: {params}")
            cursor.execute(query, params)
            conn.commit()
            logger.log_info(f"[update_feedback] Rows affected: {cursor.rowcount}")
            if cursor.rowcount == 0:
                logger.log_info(f"[update_feedback] No rows updated for feedback_id={feedback_id}")
            # Insert into feedback_assignment_history if assignment or status changed
            if insert_history and changed_by is not None:
                try:
                    cursor.execute(
                        "INSERT INTO feedback_assignment_history (feedback_id, assigned_to, status, changed_by) VALUES (%s, %s, %s, %s)",
                        (feedback_id, assigned_to, status, changed_by)
                    )
                    conn.commit()
                    logger.log_info(f"[update_feedback] Inserted into feedback_assignment_history for feedback_id={feedback_id}")
                except Exception as hist_ex:
                    logger.log(f"[update_feedback] Failed to insert feedback_assignment_history: {hist_ex}")
        else:
            logger.log_info(f"[update_feedback] No updates to perform for feedback_id={feedback_id}")
        cursor.close()
        conn.close()
        return {"success": True}
    except Exception as ex:
        logger.log("update_feedback()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/feedback/project-liked-questions/{project_id}")
def get_project_liked_questions(project_id: int):
    try:
        import random
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        
        # First, generate questions from documents
        doc_query = """
            SELECT file_name, original_file_name
            FROM documents
            WHERE project_id = %s AND status = 'embedded'
            LIMIT 5
        """
        cursor.execute(doc_query, (project_id,))
        documents = cursor.fetchall()
        print(f"[get_project_liked_questions] Found {len(documents)} documents for project {project_id}")
        document_feedbacks = []
        for doc in documents:
            question = f"Explain the contents of {doc['original_file_name']}"
            document_feedbacks.append({
                'question': clean_and_title_case_query(question),
                'created_at': datetime.now(),
                'answer': '',
                'user_name': 'System'
            })
        
        # Then, get liked questions
        query = """
            SELECT f.question, f.created_at, cm.content as answer, u.user_name as user_name
            FROM entry_feedback f
            LEFT JOIN conversation_messages cm ON cm.id = f.entry_id AND cm.role = 'assistant'
            LEFT JOIN users u ON f.user_id = u.id
            WHERE f.liked = 1 AND f.project_id = %s AND f.question IS NOT NULL AND f.question != '' AND LENGTH(f.question) > 5
            AND TRIM(f.question) != ''
            AND (LENGTH(f.question) - LENGTH(REPLACE(f.question, ' ', '')) + 1) BETWEEN 10 AND 200
        """
        cursor.execute(query, (project_id,))
        liked_feedbacks = cursor.fetchall()
        print(f"[get_project_liked_questions] Found {len(liked_feedbacks)} liked feedbacks for project {project_id}")
        
        if len(liked_feedbacks) > 10:
            liked_feedbacks = random.sample(liked_feedbacks, 10)
            print(f"[get_project_liked_questions] Randomly selected 10 liked feedbacks")
        
        cursor.close()
        conn.close()
        
        # Use liked questions if available, otherwise document questions
        if liked_feedbacks:
            feedbacks = liked_feedbacks
            print(f"[get_project_liked_questions] Returning {len(feedbacks)} liked questions")
        else:
            feedbacks = document_feedbacks
            print(f"[get_project_liked_questions] Returning {len(feedbacks)} document questions")
        
        # Clean questions by removing stopwords
        for feedback in feedbacks:
            feedback['question'] = clean_and_title_case_query(feedback['question'])
        
        # Decrypt answers
        for feedback in feedbacks:
            if feedback['answer']:
                try:
                    feedback['answer'] = decrypt(feedback['answer'])
                except Exception as e:
                    feedback['answer'] = ''
        
        return {"success": True, "questions": feedbacks}
    except Exception as ex:
        print("get_project_liked_questions()", ex)
        return {"success": False, "message": str(ex)}

@app.get("/auth/verify-email")
def verify_email(token: str, request: Request):
    from auth.jwt_utils import decode_access_token
    from auth.db import log_user_activity
    
    payload = decode_access_token(token)
    if not payload:
        return {"error": "Invalid or expired token."}
    
    user_id = payload.get("user_id")
    if not user_id:
        return {"error": "Invalid token."}
    
    # Update is_email_verified
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    query = "UPDATE users SET is_email_verified = b'1' WHERE id = %s"
    cursor.execute(query, (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    # Log activity
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")
    try:
        log_user_activity(user_id, None, "email_verified", "Email verified successfully", user_agent, client_ip)
    except Exception as e:
        print(f"Failed to log activity: {e}")
    
    return {"message": "Verified Successfully"}

@app.post("/auth/forgot-password")
def forgot_password(request: UserForgotPasswordRequest, req: Request):
    print(f"Forgot password request for email: {request.email}")
    from auth.db import is_email_account_exist, send_reset_password_email
    
    if not request.email:
        print("No email provided")
        raise HTTPException(status_code=400, detail="Please enter a valid email.")
    
    is_email_exist = is_email_account_exist(request.email)
    print(f"Email exists: {is_email_exist}")
    if not is_email_exist:
        print("Email not found")
        raise HTTPException(status_code=404, detail="No account found with this email. Please check your email.")
    
    root_url = "https://antragpt.tallywalas.com"
    print(f"[forgot_password] Root URL: {root_url}")
    is_email_sent = send_reset_password_email(request.email, root_url)
    print(f"Email sent: {is_email_sent}")
    if not is_email_sent:
        print("Failed to send email")
        raise HTTPException(status_code=500, detail="Oops, something went wrong. Reset password email could not be sent. Please try again later.")
    
    return {"message": "Reset password email has been sent successfully. Please check your email."}

@app.post("/auth/reset-password")
def reset_password(request: UserResetPasswordRequest, req: Request):
    from auth.db import update_password
    from auth.jwt_utils import decode_access_token
    
    payload = decode_access_token(request.token)
    if not payload:
        raise HTTPException(status_code=400, detail="Invalid or expired token.")
    
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid token.")
    
    # Update password
    update_password(user_id, request.new_password)
    
    return {"message": "Password reset successfully. You can now log in with your new password."}

@app.post("/documents/{document_id}/request-delete")
def request_delete_document(document_id: int, request: Request):
    try:
        logger.log_info(f"[request_delete_document] Starting request for document_id: {document_id}")

        # Check if user is authenticated
        token = request.headers.get("Authorization")
        if not token or not token.startswith("Bearer "):
            logger.log_info(f"[request_delete_document] Invalid token format for document_id: {document_id}")
            raise HTTPException(status_code=401, detail="Invalid token.")
        token = token[7:]
        from auth.jwt_utils import decode_access_token
        payload = decode_access_token(token)
        if not payload:
            logger.log_info(f"[request_delete_document] Invalid token for document_id: {document_id}")
            raise HTTPException(status_code=401, detail="Invalid token.")
        user_id = payload.get("user_id")
        if not user_id:
            logger.log_info(f"[request_delete_document] Invalid token payload for document_id: {document_id}")
            raise HTTPException(status_code=400, detail="Invalid token.")

        logger.log_info(f"[request_delete_document] User {user_id} requesting deletion of document {document_id}")

        # Update document status to 'delete_requested'
        success = db.update_document_status(document_id, 'delete_requested')
        if not success:
            logger.log_info(f"[request_delete_document] Document {document_id} not found or update failed")
            raise HTTPException(status_code=404, detail="Document not found")

        logger.log_info(f"[request_delete_document] Successfully marked document {document_id} for deletion by user {user_id}")
        return {"success": True, "message": "Document marked for deletion"}
    except HTTPException as he:
        logger.log_info(f"[request_delete_document] HTTPException for document_id {document_id}: {he.detail}")
        raise he
    except Exception as e:
        logger.log(f"[request_delete_document] Unexpected error for document_id {document_id}", e)
        raise HTTPException(status_code=500, detail="Internal server error")

def reprocess_document(project_id: int, request: Request):
    try:
        # Check if user is authenticated
        token = request.headers.get("Authorization")
        if not token or not token.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid token.")
        token = token[7:]
        from auth.jwt_utils import decode_access_token
        payload = decode_access_token(token)
        if not payload or 'user_id' not in payload:
            raise HTTPException(status_code=401, detail="Invalid token.")
        user_id = payload['user_id']
        
        # Check if the user owns the project or is assigned
        conn = mysql.connector.connect(**config.MYSQL_CONNECTION)
        cursor = conn.cursor()
        cursor.execute("SELECT owner_id FROM Projects WHERE project_id = %s", (project_id,))
        owner = cursor.fetchone()
        if not owner or owner[0] != user_id:
            # Check if assigned
            cursor.execute("SELECT 1 FROM project_users WHERE project_id = %s AND user_id = %s", (project_id, user_id))
            assigned = cursor.fetchone()
            if not assigned:
                conn.close()
                raise HTTPException(status_code=403, detail="Access denied.")
        
        # Reset all index jobs for documents in the project to pending
        cursor.execute("UPDATE index_jobs SET status = 'pending' WHERE document_id IN (SELECT id FROM documents WHERE project_id = %s)", (project_id,))
        
        # Reset all documents in the project to pending
        cursor.execute("UPDATE documents SET status = 'pending' WHERE project_id = %s", (project_id,))
        conn.commit()
        conn.close()
        
        return {"success": True, "message": "Project reprocessing initiated."}
    except HTTPException:
        raise
    except Exception as e:
        print(f"Reprocess error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error.")

@app.get("/projects/{project_id}/has-running-jobs")
def check_project_has_running_jobs(project_id: int):
    try:
        jobs = database.fetch_index_jobs_for_project(project_id)
        has_non_editable = any(job['status'] not in ('embedded', 'failed', 'completed') for job in jobs)
        can_edit = not has_non_editable
        print(f"[check_project_has_running_jobs] Project {project_id} can_edit: {can_edit}")
        return {"success": True, "can_edit": can_edit}
    except Exception as e:
        print(f"Error checking running jobs for project {project_id}: {e}")
        return {"success": False, "error": str(e)}


@app.post("/chunks/details")
def get_chunks_details(data: dict, request: Request):
    try:
        # Get user_id from JWT token
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            raise HTTPException(status_code=401, detail="Authorization token required")
        
        token = auth_header.split(' ')[1]
        from auth.jwt_utils import decode_access_token
        payload = decode_access_token(token)
        if not payload or 'user_id' not in payload:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user_id = payload['user_id']
        
        chunk_ids = data.get('chunk_ids', [])
        if not chunk_ids:
            return {"chunks": []}
        
        print(f"[DEBUG] get_chunks_details: user_id={user_id}, chunk_ids={chunk_ids}")
        
        # Fetch chunks with file names
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        
        # Query chunks
        placeholders = ','.join(['%s'] * len(chunk_ids))
        query = f"""
            SELECT dc.id as chunk_id, dc.chunk_text as content, d.file_name, d.original_file_name, d.project_id
            FROM document_chunks dc
            JOIN documents d ON dc.document_id = d.id
            WHERE dc.id IN ({placeholders})
        """
        print(f"[DEBUG] Query: {query}")
        print(f"[DEBUG] Params: {chunk_ids}")
        cursor.execute(query, chunk_ids)
        
        chunks = cursor.fetchall()
        cursor.close()
        conn.close()
        
        print(f"[DEBUG] Found chunks: {len(chunks)}")
        
        # Format response
        result = [
            {
                "chunk_id": chunk['chunk_id'],
                "content": chunk['content'],
                "file_name": chunk['file_name'],
                "original_file_name": chunk['original_file_name']
            }
            for chunk in chunks
        ]
        
        return {"chunks": result}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[DEBUG] Error in get_chunks_details: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")





@app.get("/chunks/project/{project_id}")
def get_project_chunks(
    project_id: int, 
    page: int = Query(1, ge=1), 
    limit: int = Query(20, ge=1, le=100), 
    request: Request = None
):
    try:
        # Get user_id from JWT token (same as in /chunks/details)
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            raise HTTPException(status_code=401, detail="Authorization token required")
        
        token = auth_header.split(' ')[1]
        payload = decode_access_token(token)
        if not payload or 'user_id' not in payload:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user_id = payload['user_id']
        
        print(f"[DEBUG] get_project_chunks: user_id={user_id}, project_id={project_id}, page={page}, limit={limit}")
        
        # Connect to MySQL
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        
        # Calculate offset
        offset = (page - 1) * limit
        
        # First, get total count for has_more (only for embedded documents)
        count_query = """
            SELECT COUNT(*) as total
            FROM document_chunks dc
            JOIN documents d ON dc.document_id = d.id
            WHERE d.project_id = %s AND d.status = 'embedded'
        """
        cursor.execute(count_query, (project_id,))
        total_result = cursor.fetchone()
        total_chunks = total_result['total'] if total_result else 0
        
        # Query chunks with pagination (only for embedded documents)
        query = """
            SELECT dc.id as chunk_id, dc.chunk_text as content, d.file_name, d.original_file_name, d.project_id
            FROM document_chunks dc
            JOIN documents d ON dc.document_id = d.id
            WHERE d.project_id = %s AND d.status = 'embedded'
            ORDER BY dc.id  -- Optional: order by ID for consistency
            LIMIT %s OFFSET %s
        """
        print(f"[DEBUG] Query: {query}")
        print(f"[DEBUG] Params: {(project_id, limit, offset)}")
        cursor.execute(query, (project_id, limit, offset))
        
        chunks = cursor.fetchall()
        cursor.close()
        conn.close()
        
        print(f"[DEBUG] Found chunks: {len(chunks)}, total: {total_chunks}")
        
        # Determine has_more
        has_more = (offset + len(chunks)) < total_chunks
        
        # Format response
        result = [
            {
                "chunk_id": chunk['chunk_id'],
                "content": chunk['content'],
                "file_name": chunk['file_name'],
                "original_file_name": chunk['original_file_name']
            }
            for chunk in chunks
        ]
        
        return {"chunks": result, "has_more": has_more}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[DEBUG] Error in get_project_chunks: {e}")

@app.get("/chunks/{chunk_id}")
def get_chunk_text(chunk_id: int, request: Request):
    try:
        # Get user_id from JWT token
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return {"success": False, "error": "Authorization token required"}
        
        token = auth_header.split(' ')[1]
        from auth.jwt_utils import decode_access_token
        payload = decode_access_token(token)
        if not payload or 'user_id' not in payload:
            return {"success": False, "error": "Invalid token"}
        
        user_id = payload['user_id']
        
        # Fetch chunk text and project_id
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT dc.chunk_text, dc.project_id, p.owner_id
            FROM document_chunks dc
            JOIN projects p ON dc.project_id = p.project_id
            WHERE dc.id = %s
        """, (chunk_id,))
        chunk = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not chunk:
            return {"success": False, "error": "Chunk not found"}
        
        # Check if user owns the project or is assigned
        if chunk['owner_id'] != user_id:
            # Check if assigned
            conn = mysql.connector.connect(**MYSQL_CONNECTION)
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM project_users WHERE project_id = %s AND user_id = %s", (chunk['project_id'], user_id))
            assigned = cursor.fetchone()
            cursor.close()
            conn.close()
            if not assigned:
                return {"success": False, "error": "Access denied"}
        
        return {"success": True, "chunk_text": chunk['chunk_text']}
    except Exception as e:
        print(f"Error fetching chunk {chunk_id}: {e}")
        return {"success": False, "error": str(e)}




@app.post("/chunk-view")
async def log_chunk_view(request: Request):
    try:
        # Get user_id from JWT token
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return {"success": False, "error": "Authorization token required"}
        
        token = auth_header.split(' ')[1]
        from auth.jwt_utils import decode_access_token
        payload = decode_access_token(token)
        if not payload or 'user_id' not in payload:
            return {"success": False, "error": "Invalid token"}
        
        user_id = payload['user_id']
        
        data = await request.json()
        chunk_id = data.get('chunk_id')
        conversation_id = data.get('conversation_id')
        
        if not chunk_id or not conversation_id:
            return {"success": False, "error": "chunk_id and conversation_id required"}
        
        # Insert into chunk_views table (assuming it exists)
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO chunk_views (user_id, chunk_id, conversation_id, viewed_at)
            VALUES (%s, %s, %s, NOW())
        """, (user_id, chunk_id, conversation_id))
        conn.commit()
        cursor.close()
        conn.close()
        
        return {"success": True}
    except Exception as e:
        print(f"Error logging chunk view: {e}")
        return {"success": False, "error": str(e)}



@app.get("/project/{project_id}/prompt")
def get_project_prompt(project_id: int, request: Request):
    try:
        # Authenticate user
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            raise HTTPException(status_code=401, detail="Authorization token required")
        
        token = auth_header.split(' ')[1]
        payload = decode_access_token(token)
        if not payload or 'user_id' not in payload:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user_id = payload['user_id']
        
        print(f"[DEBUG] get_project_prompt: user_id={user_id}, project_id={project_id}")
        
        # Connect to MySQL
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        
        # Query for system_prompt
        query = "SELECT system_prompt FROM project_prompts WHERE project_id = %s"
        cursor.execute(query, (project_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        system_prompt = result['system_prompt'] if result else ''
        print(f"[DEBUG] Found prompt: {bool(system_prompt)}")
        
        return {"system_prompt": system_prompt}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[DEBUG] Error in get_project_prompt: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.put("/project/{project_id}/prompt")
def update_project_prompt(project_id: int, data: dict, request: Request):
    try:
        # Authenticate user
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            raise HTTPException(status_code=401, detail="Authorization token required")
        
        token = auth_header.split(' ')[1]
        payload = decode_access_token(token)
        if not payload or 'user_id' not in payload:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user_id = payload['user_id']
        system_prompt = data.get('system_prompt', '')
        
        print(f"[DEBUG] update_project_prompt: user_id={user_id}, project_id={project_id}, prompt_length={len(system_prompt)}")
        
        # Connect to MySQL
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor()
        
        # Insert or update
        query = """
            INSERT INTO project_prompts (project_id, system_prompt) 
            VALUES (%s, %s) 
            ON DUPLICATE KEY UPDATE system_prompt = VALUES(system_prompt)
        """
        cursor.execute(query, (project_id, system_prompt))
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"[DEBUG] Updated prompt for project {project_id}")
        
        return {"message": "System prompt updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[DEBUG] Error in update_project_prompt: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
