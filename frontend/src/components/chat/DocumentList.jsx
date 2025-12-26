export default function DocumentList({ documents }) {
  return (
    <div className="px-4 border-t border-[#E5E5E5] mt-4">
      <h4 className="text-sm font-medium text-[#202123] mb-2">Project Documents</h4>
      <div className="space-y-2 max-h-60 overflow-y-auto">
        {documents.length === 0 ? (
          <p className="text-xs text-[#6B6C7B] px-3 py-2">No documents found</p>
        ) : (
          documents.map((document) => (
            <div key={document.id + '-' + documents.indexOf(document)} className="px-3 py-2 bg-transparent hover:bg-[#EDEDED] rounded-lg">
              <div className="flex items-start justify-between mb-1">
                <h5 className="text-sm font-medium text-[#6B6C7B]">{document.filename}</h5>
                <span className="text-xs text-[#6B6C7B] bg-[#EDEDED] px-2 py-1 rounded">{document.status}</span>
              </div>
              <p className="text-xs text-[#8E8EA0] mb-1">Size: {document.size_bytes ? `${(document.size_bytes / 1024).toFixed(1)} KB` : 'Unknown'}</p>
              <p className="text-xs text-[#6B6C7B]">{new Date(document.created_at).toLocaleDateString()}</p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
