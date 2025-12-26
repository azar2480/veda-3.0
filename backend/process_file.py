from sympy import content

from util.pdf_parser import pdf_parser, doc_parser
from util.hybrid_chunker import HybridChunker
import os
from doc_reader import read_pdf_file_with_header_more_advance
from database import store_chunks_mysql, mark_document_as_rejected, insert_index_job, update_index_job_status, get_project_id_from_document_id, update_index_job_status_by_document

def process_file(doc_id, file_path):
    project_id = get_project_id_from_document_id(doc_id)
    # Update index job status to processing
    update_index_job_status_by_document(doc_id, 'processing', 'Reading document')
    print(f"📄 Reading file: {file_path}")
    try:
        file_ext = os.path.basename(file_path).lower().split('.')[-1]
        if file_ext == 'pdf':
            doc = pdf_parser.parse_pdf(file_path, os.path.basename(file_path))
        elif file_ext in ['doc', 'docx']:
            doc = doc_parser.parse_doc(file_path, os.path.basename(file_path))
        else:
            raise ValueError(f"Unsupported file type: {file_ext}")
        update_index_job_status_by_document(doc_id, 'processing', 'Parsing document')
        chunker = HybridChunker()
        chunked_objects = chunker.chunk_document(doc)
        update_index_job_status_by_document(doc_id, 'processing', 'Chunking document')
        chunks = chunked_objects
        if not chunks:
            raise ValueError("No chunks generated")
        update_index_job_status_by_document(doc_id, 'processing', 'Preparing chunks')
    except Exception as e:
        error_msg = f"Parsing/Chunking failed: {str(e)}"
        print(error_msg)
        mark_document_as_rejected(doc_id)
        update_index_job_status_by_document(doc_id, 'failed', error_msg)
        return

    # Store chunks
    print(f"Storing {len(chunks)} chunks for doc_id {doc_id}")
    update_index_job_status_by_document(doc_id, 'processing', 'Storing chunks')
    store_chunks_mysql(chunks, doc_id, file_path)
    print(f"Chunks stored for doc_id {doc_id}")
    update_index_job_status_by_document(doc_id, 'chunked', 'Chunks stored successfully')

