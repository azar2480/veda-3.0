
import database as db
import qdrant_opration as qo
import process_file as pf
import logging as log
import config
from config import  file_path_url_template
log.basicConfig(filename='background_worker.log',level=log.ERROR, format='%(asctime)s - %(levelname)s - %(message)s')

def update_processed_document_status_to_embedded():
    try:
        docs = db.fetch_chunked_documents()
        for row in docs:
            try:
                print("update_processed_document_status_to_embedded running")
                doc_id = row['id']
                db.update_document_status_to_embedded(doc_id)
            except Exception as ex:
                log.error(f"update_document_status_to_embedded() error: {ex}", exc_info=True)
    except Exception as ex:
        log.error(f"update_processed_document_status_to_embedded() error: {ex}", exc_info=True)



def process_chunked_documents():
    try:
        # process file and create vectors.
        chunks = db.fetch_chunked_documents()
        if len(chunks) > 0:
            print(f"process_chunked_documents: fetched {len(chunks)} chunked documents")
        for row in chunks:
            try:
                print("process_chunked_documents running")
                doc_id = row['id']
                db.update_index_job_status_by_document(doc_id, 'processing', 'Embedding chunks')
                project_id = db.get_project_id_from_document_id(doc_id)
                qo.push_chunks_to_qdrant(doc_id, project_id=project_id)
                # Update job status to embedded
                # Assuming one job per document, find and update
                # For now, since we don't have job_id here, perhaps update based on document_id
                # But to keep it simple, maybe add a function to update job by document_id
                db.update_index_job_status_by_document(doc_id, 'embedded', 'Embedding completed')
            except Exception as ex:
                log.error(f"process_pending_documents() error: {ex}", exc_info=True)
                db.update_index_job_status_by_document(doc_id, 'failed', f'Embedding failed: {str(ex)}')
    except Exception as ex:
        log.error(f"process_pending_documents() error: {ex}", exc_info=True)




import os  # Add this import if not already present
def process_pending_documents():
    try:
        # Fetch pending documents
        documents = db.fetch_pending_documents(2)

        # Filter only approved projects
        approved_documents = []
        for doc in documents:
            project_id = db.get_project_id_from_document_id(doc['id'])
            if db.is_project_approved(project_id):
                approved_documents.append(doc)
        documents = approved_documents

        if len(documents) > 0:
            print(f"process_pending_documents: fetched {len(documents)} pending documents for approved projects")

        for row in documents:
            try:
                doc_id = row['id']
                original_file_name = row.get('original_file_name')  # e.g., 'invoice_123.pdf'

                # Validate and build file path
                if not original_file_name:
                    raise ValueError(f"Missing original_file_name for doc_id {doc_id}")

                # Extract extension and build standardized file name
                extension = os.path.splitext(original_file_name)[1]
                standardized_file_name = f"{doc_id}{extension}"    
                file_path = file_path_url_template.format(standardized_file_name)

                print(f"process_pending_documents running for doc_id {doc_id}, file: {original_file_name}")
                pf.process_file(doc_id, file_path)
                print(f"process_pending_documents: processed doc_id {doc_id}")

            except Exception as ex:
                print(f"process_pending_documents error for doc_id {row['id']}: {ex}")
                log.error(f"process_pending_documents() error: {ex}", exc_info=True)

    except Exception as ex:
        log.error(f"process_pending_documents() error: {ex}", exc_info=True)



def process_pending_documents_old():
    try:
        # process file and create vectors.
        documents = db.fetch_pending_documents(2)
        # Filter to only include documents from approved projects
        approved_documents = []
        for doc in documents:
            project_id = db.get_project_id_from_document_id(doc['id'])
            if db.is_project_approved(project_id):  # Assuming this function exists in db; if not, add it
                approved_documents.append(doc)
        documents = approved_documents
        if len(documents) > 0:
            print(f"process_pending_documents: fetched {len(documents)} pending documents for approved projects")
        for row in documents:
            try:
                print("process_pending_documents running for doc_id", row['id'])
                doc_id = row['id']
                file_path = file_path_url_template.format(doc_id)
                pf.process_file(doc_id, file_path)
                print(f"process_pending_documents: processed doc_id {doc_id}")
            except Exception as ex:
                print(f"process_pending_documents error for doc_id {row['id']}: {ex}")
                log.error(f"process_pending_documents() error: {ex}", exc_info=True)
    except Exception as ex:
        log.error(f"process_pending_documents() error: {ex}", exc_info=True)

def process_delete_request_documents():
    try:
        # delete vectors by document id.
        delete_request_documents = db.fetch_delete_requested_documents(12)
        for row in delete_request_documents:
            try:
                print(f"process_delete_request_documents running for doc_id {row['id']}")
                doc_id = row['id']
                if qo.delete_chunk_vectors_by_document_id(doc_id):
                    if not qo.is_vectors_exist_for_document_id(doc_id):
                        db.delete_document_in_db(doc_id)
                    else:
                        print(f"Vectors still exist for doc_id {doc_id} after deletion attempt")
                else:
                    print(f"Failed to delete vectors for doc_id {doc_id}")
            except Exception as ex:
                log.error(f"process_delete_request_documents() error: {ex}", exc_info=True)
    except Exception as ex:
        log.error(f"process_delete_request_documents() error: {ex}", exc_info=True)





def process_delete_project_requests():
    try:
        # delete project collection and mark project as deleted.
        delete_request_projects = db.fetch_delete_requested_projects(2)
        for row in delete_request_projects:
            try:
                print("fetch_delete_requested_projects running")
                project_id = row['project_id']
                collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}"
                qo.qdrant_client.delete_collection(collection_name)
                print(f"Deleted collection {collection_name} for project {project_id}")
                db.delete_project_in_db(project_id)
                db.update_documents_is_active_by_project(project_id, 0)
                print(f"Marked all documents inactive for project {project_id}")
            except Exception as ex:
                log.error(f"process_delete_project_requests() error: {ex}", exc_info=True)
    except Exception as ex:
        log.error(f"process_delete_project_requests() error: {ex}", exc_info=True)





# def process_update_request_documents():
#     try:
#         # update vectors by document id
#         documents = db.fetch_update_requested_documents(2)
#         for row in documents:
#             try:
#                 print("fetch_update_documents running")
#                 doc_id = row['id']
#                 if not qo.is_vectors_exist_for_document_id(doc_id):
#                     qo.push_chunks_to_qdrant(doc_id, max_batch_tokens=90000, max_items=100)
#                 else:
#                     qo.delete_chunk_vectors_by_document_id(doc_id)
#             except Exception as ex:
#                 log.error(f"process_update_request_documents() error: {ex}", exc_info=True)
#
#     except Exception as ex:
#         log.error(f"process_update_request_documents() error: {ex}", exc_info=True)