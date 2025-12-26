from database import insert_index_job
import os
import mysql.connector
from config import MYSQL_CONNECTION
import hashlib  # Assuming hashlib is needed for hash calculation

def approve_project(project_id, status=0):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        cursor = conn.cursor(dictionary=True)
        # Check current approval status
        cursor.execute("SELECT is_approved FROM Projects WHERE project_id = %s", (project_id,))
        current = cursor.fetchone()
        if current and status == 0 and current['is_approved'] == 1:
            return False
        cursor.execute("UPDATE Projects SET is_approved=%s WHERE project_id=%s", (status, project_id))
        if status == 1:
            cursor.execute("UPDATE documents SET is_approved=1 WHERE project_id=%s AND status='pending'", (project_id,))
            # Fetch the approved documents and insert index jobs
            cursor.execute("SELECT id FROM documents WHERE project_id=%s AND status='pending'", (project_id,))
            approved_docs = cursor.fetchall()
            for doc in approved_docs:
                doc_id = doc['id']
                job_id = insert_index_job(project_id, doc_id, 'pending', conn=conn)
        conn.commit()
        return True
    except Error as e:
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()

def change_project_public_status(project_id, is_public):
    print(f"[change_project_public_status] Connecting to DB...")
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        cursor = conn.cursor()
        print(f"[change_project_public_status] Setting is_public={int(is_public)} for project_id={project_id}")
        cursor.execute("UPDATE Projects SET is_public=%s WHERE project_id=%s", (int(is_public), project_id))
        conn.commit()
        print(f"[change_project_public_status] Project public status updated.")
        return True
    except Error as e:
        print(f"[change_project_public_status] Error occurred: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()
def delete_project_by_id(project_id):
    print(f"[delete_project_by_id] Connecting to DB...")
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        cursor = conn.cursor()
        print(f"[delete_project_by_id] Starting transaction for project_id={project_id}")
        conn.start_transaction()
        print(f"[delete_project_by_id] Setting is_active=0 for all documents of project_id={project_id}")
        cursor.execute("UPDATE documents SET is_active=0, status = 'delete_requested' WHERE project_id = %s", (project_id,))
        print(f"[delete_project_by_id] Setting is_deleted=1 for project_id={project_id}")
        cursor.execute("UPDATE Projects SET is_deleted=1 WHERE project_id = %s", (project_id,))
        conn.commit()
        print(f"[delete_project_by_id] Transaction committed. Project marked as deleted.")
        return True
    except Error as e:
        print(f"[delete_project_by_id] Error occurred: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()

def assign_users_to_project(project_id, user_ids, assigned_by):
    print(f"[assign_users_to_project] Connecting to DB...")
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        cursor = conn.cursor()
        print(f"[assign_users_to_project] Checking if assigned_by={assigned_by} is the owner of project_id={project_id}")
        cursor.execute("SELECT owner_id FROM Projects WHERE project_id = %s", (project_id,))
        result = cursor.fetchone()
        if not result or result[0] != assigned_by:
            print(f"[assign_users_to_project] Access denied: assigned_by is not the owner")
            return False
        
        print(f"[assign_users_to_project] Replacing users for project {project_id} with {user_ids}")
        # Delete existing assignments
        cursor.execute("DELETE FROM project_users WHERE project_id = %s", (project_id,))
        # Insert new assignments
        for user_id in user_ids:
            cursor.execute("""
                INSERT INTO project_users (project_id, user_id, assigned_by, assigned_at)
                VALUES (%s, %s, %s, NOW())
            """, (project_id, user_id, assigned_by))
        
        conn.commit()
        print(f"[assign_users_to_project] Users updated successfully")
        return True
    except Error as e:
        print(f"[assign_users_to_project] Error occurred: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()
def create_project_with_documents(project_name, owner_id, is_public, files):
    print(f"[create_project_with_documents] Connecting to DB...")
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        print(f"[create_project_with_documents] Creating cursor and starting transaction...")
        cursor = conn.cursor()
        conn.start_transaction()
        print(f"[create_project_with_documents] Inserting project: name={project_name}, owner_id={owner_id}, is_public={is_public}")
        cursor.execute(
            """
            INSERT INTO Projects (project_name, owner_id, is_public)
            VALUES (%s, %s, %s)
            """,
            (project_name, owner_id, is_public)
        )
        project_id = cursor.lastrowid
        print(f"[create_project_with_documents] Project inserted with id={project_id}")
        print(f"[create_project_with_documents] Checking for duplicate file hashes...")
        for file in files:
            print(f"[create_project_with_documents] Checking file hash for file: {file['name']} hash={file['hash']}")
            cursor.execute("SELECT id FROM documents WHERE project_id = %s and file_hash = %s", (project_id, file['hash'],))
            exists = cursor.fetchone()  # Always fetch result after execute
            # Ensure all results are read before next query or close
            while cursor.nextset():
                pass
            if exists:
                print(f"[create_project_with_documents] Duplicate file hash found for {file['name']}! Rolling back.")
                conn.rollback()
                raise Exception(f"File with hash {file['hash']} already exists. Transaction rolled back.")

        print(f"[create_project_with_documents] No duplicates found. Inserting documents...")
        import os
        save_dir = r"D:\websites\antraweb_ai\App_Data\Documents"
        for file in files:
            print(f"[create_project_with_documents] Inserting document for file: {file['name']}")
            cursor.execute(
                """
                INSERT INTO documents (
                    file_name, original_file_name, category, description, created_on, is_active, keywords, file_hash, file_extension, status, name, is_approved, user_id, include_in_search, is_public, is_chunk_summary_created, index_name, project_name, org_id, project_id, job_type
                ) VALUES (
                    %s, %s, %s, %s, NOW(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                (
                    file['name'],                # file_name
                    file['original_name'],       # original_file_name
                    'default',                   # category
                    '',                          # description
                    '',                          # keywords
                    1,                           # is_active
                    file['hash'],                # file_hash
                    file['extension'],           # file_extension
                    'pending',                   # status
                    file['name'],                # name
                    0,                           # is_approved
                    owner_id,                    # user_id
                    0,                           # include_in_search
                    is_public,                   # is_public
                    0,                           # is_chunk_summary_created
                    '',                          # index_name
                    project_name,                # project_name
                    '',                          # org_id
                    project_id,                  # project_id
                    'index'                      # job_type
                )
            )
            doc_id = cursor.lastrowid
            print(f"[create_project_with_documents] Document inserted with id={doc_id}. Updating file_name to _{doc_id}...")
            cursor.execute("UPDATE documents SET file_name=%s WHERE id=%s", (f"_{doc_id}", doc_id))
            print(f"[create_project_with_documents] file_name updated to _{doc_id} for document id={doc_id}")
            # Save file to server path as <id>.<ext>
            file_path = os.path.join(save_dir, f"_{doc_id}.{file['extension']}")
            with open(file_path, "wb") as f:
                f.write(file.get('content', b''))
            print(f"[create_project_with_documents] File saved: {file_path}")
        print(f"[create_project_with_documents] All documents inserted. Assigning users to project...")
        # Get admin users
        cursor.execute("""
            SELECT u.id FROM users u
            JOIN user_role_assignments ura ON u.id = ura.user_id
            JOIN user_roles ur ON ura.role_id = ur.id
            WHERE ur.role_name = 'Admin'
        """)
        admins = cursor.fetchall()
        user_ids = [owner_id] + [row[0] for row in admins]
        # Assign users to project
        for user_id in user_ids:
            cursor.execute("""
                INSERT INTO project_users (project_id, user_id, assigned_by, assigned_at)
                VALUES (%s, %s, %s, NOW())
            """, (project_id, user_id, owner_id))
        print(f"[create_project_with_documents] Users assigned. Committing transaction...")
        conn.commit()
        print(f"[create_project_with_documents] Transaction committed. Returning project_id={project_id}")
        return project_id
    except Error as e:
        print(f"[create_project_with_documents] Error occurred: {e}. Rolling back transaction.")
        conn.rollback()
        return None
    finally:
        print(f"[create_project_with_documents] Closing cursor and connection.")
        cursor.close()
        conn.close()


def update_project_with_documents(project_id, project_name, is_public, keep_files, new_files):
    print(f"[update_project_with_documents] Connecting to DB...")
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    skipped_files = []
    try:
        print(f"[update_project_with_documents] Creating cursor and starting transaction...")
        cursor = conn.cursor()
        conn.start_transaction()
        
        # Get owner_id
        cursor.execute("SELECT owner_id FROM Projects WHERE project_id = %s", (project_id,))
        owner_id = cursor.fetchone()[0]
        
        # Get current documents
        cursor.execute("SELECT id, file_name FROM documents WHERE project_id = %s", (project_id,))
        current_docs = cursor.fetchall()
        current_doc_ids = {doc[0]: doc[1] for doc in current_docs}
        
        # Files to keep
        keep_ids = {f['id'] for f in keep_files}
        
        # Determine if files are being removed or added
        files_removed = any(doc_id not in keep_ids for doc_id in current_doc_ids)
        files_added = bool(new_files)
        
        # Update project details
        print(f"[update_project_with_documents] Updating project: id={project_id}, name={project_name}, is_public={is_public}")
        if files_added:
            # If new files added, reset approval and summary
            cursor.execute(
                "UPDATE Projects SET project_name=%s, is_public=%s, is_approved=0, summary_created=0 WHERE project_id=%s",
                (project_name, is_public, project_id)
            )
        elif files_removed:
            # If files removed, reset summary (keep approval status)
            cursor.execute(
                "UPDATE Projects SET project_name=%s, is_public=%s, summary_created=0 WHERE project_id=%s",
                (project_name, is_public, project_id)
            )
        else:
            # No file changes, keep approval and summary status
            cursor.execute(
                "UPDATE Projects SET project_name=%s, is_public=%s WHERE project_id=%s",
                (project_name, is_public, project_id)
            )
        
        # Mark removed files as inactive
        for doc_id in current_doc_ids:
            if doc_id not in keep_ids:
                print(f"[update_project_with_documents] Marking document {doc_id} as inactive")
                cursor.execute("UPDATE documents SET status='delete_requested' WHERE id=%s", (doc_id,))
        
        # Add new files
        import os
        save_dir = r"D:\websites\antraweb_ai\App_Data\Documents"
        for file in new_files:
            print(f"[update_project_with_documents] Checking hash for new file: {file['name']} hash={file['hash']}")
            cursor.execute("SELECT id FROM documents WHERE project_id = %s AND file_hash = %s AND status NOT IN ('deleted', 'delete_requested')", (project_id, file['hash']))
            exists = cursor.fetchone()
            if exists:
                print(f"[update_project_with_documents] File with hash {file['hash']} already exists in this project. Skipping.")
                skipped_files.append(file['name'])
                continue
            
            print(f"[update_project_with_documents] Inserting new document for file: {file['name']}")
            cursor.execute(
                """
                INSERT INTO documents (
                    file_name, original_file_name, category, description, created_on, is_active, keywords, file_hash, file_extension, status, name, is_approved, user_id, include_in_search, is_public, is_chunk_summary_created, index_name, project_name, org_id, project_id, job_type
                ) VALUES (
                    %s, %s, %s, %s, NOW(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                (
                    file['name'],                # file_name
                    file['original_name'],       # original_file_name
                    'default',                   # category
                    '',                          # description
                    '',                          # keywords
                    1,                           # is_active
                    file['hash'],                # file_hash
                    file['extension'],           # file_extension
                    'pending',                   # status
                    file['name'],                # name
                    0,                           # is_approved
                    owner_id,                    # user_id
                    0,                           # include_in_search
                    is_public,                   # is_public
                    0,                           # is_chunk_summary_created
                    '',                          # index_name
                    project_name,                # project_name
                    '',                          # org_id
                    project_id,                  # project_id
                    'index'                      # job_type
                )
            )
            doc_id = cursor.lastrowid
            print(f"[update_project_with_documents] New document inserted with id={doc_id}. Updating file_name to _{doc_id}...")
            cursor.execute("UPDATE documents SET file_name=%s WHERE id=%s", (f"_{doc_id}", doc_id))
            
            # Save file
            file_path = os.path.join(save_dir, f"_{doc_id}.{file['extension']}")
            with open(file_path, "wb") as f:
                f.write(file.get('content', b''))
            print(f"[update_project_with_documents] New file saved: {file_path}")
        
        print(f"[update_project_with_documents] Committing transaction...")
        conn.commit()
        print(f"[update_project_with_documents] Transaction committed. Returning True")
        return {"success": True, "skipped_files": skipped_files}
    except Error as e:
        print(f"[update_project_with_documents] Error occurred: {e}. Rolling back transaction.")
        conn.rollback()
        return {"success": False, "error": str(e)}
    finally:
        print(f"[update_project_with_documents] Closing cursor and connection.")
        cursor.close()
        conn.close()

def reindex_project(project_id, owner_id):
    """
    Reindex a project by marking existing documents as inactive, and inserting new documents.
    """
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    try:
        cursor = conn.cursor()
        print(f"[reindex_project] Marking existing documents of project_id={project_id} as inactive...")
        # Mark existing documents as inactive
        cursor.execute("UPDATE documents SET is_active=0, status='deleted' WHERE project_id = %s", (project_id,))
        
        print(f"[reindex_project] Inserting new documents for project_id={project_id}...")
        # Here you would have the logic to insert new documents
        # This is highly dependent on where the new document data is coming from
        # For example, if reindexing means to re-import from a source, you would call that logic here
        
        conn.commit()
        print(f"[reindex_project] Reindexing completed for project_id={project_id}.")
        return True
    except Error as e:
        print(f"[reindex_project] Error occurred: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()
