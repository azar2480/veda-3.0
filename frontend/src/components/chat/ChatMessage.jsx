import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';

export default function ChatMessage({ role, content, analysisSummary, onViewEvidence }) {
  const hasEvidence = analysisSummary && analysisSummary.chunk_ids && analysisSummary.chunk_ids.length > 0;

  return (
    <div className={`flex ${role === 'user' ? 'justify-end' : 'justify-start'}`}>
      <div className={`max-w-[80%] px-4 py-3 rounded-2xl shadow-sm ${role === 'user' ? 'bg-[#EDEDED] text-[#202123]' : 'bg-[#FFFFFF] border border-[#E5E5E5] text-[#202123]'}`}>
        {role === 'user' ? (
          <div className="whitespace-pre-wrap">{content}</div>
        ) : (
          <>
            <ReactMarkdown
              remarkPlugins={[remarkGfm, remarkMath]}
              rehypePlugins={[rehypeKatex]}
              components={{
                table: ({ children }) => (
                  <div className="overflow-x-auto my-2">
                    <table className="min-w-full border-collapse border border-gray-300 text-sm">
                      {children}
                    </table>
                  </div>
                ),
                thead: ({ children }) => (
                  <thead className="bg-gray-50">
                    {children}
                  </thead>
                ),
                tbody: ({ children }) => (
                  <tbody className="divide-y divide-gray-200">
                    {children}
                  </tbody>
                ),
                tr: ({ children }) => (
                  <tr className="hover:bg-gray-50">
                    {children}
                  </tr>
                ),
                th: ({ children }) => (
                  <th className="px-3 py-2 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-300">
                    {children}
                  </th>
                ),
                td: ({ children }) => (
                  <td className="px-3 py-2 whitespace-nowrap text-sm text-gray-900 border border-gray-300">
                    {children}
                  </td>
                ),
                p: ({ children }) => (
                  <p className="mb-0 last:mb-0">{children}</p>
                ),
                ul: ({ children }) => (
                  <ul className="list-disc list-inside mb-2 space-y-1">
                    {children}
                  </ul>
                ),
                ol: ({ children }) => (
                  <ol className="list-decimal list-inside mb-2 space-y-1">
                    {children}
                  </ol>
                ),
                li: ({ children }) => (
                  <li className="text-sm">{children}</li>
                ),
                code: ({ inline, children }) => (
                  inline ? (
                    <code className="bg-gray-100 px-1 py-0.5 rounded text-sm font-mono">
                      {children}
                    </code>
                  ) : (
                    <pre className="bg-gray-100 p-3 rounded text-sm font-mono overflow-x-auto mb-2">
                      <code>{children}</code>
                    </pre>
                  )
                ),
                blockquote: ({ children }) => (
                  <blockquote className="border-l-4 border-gray-300 pl-4 italic text-gray-600 mb-2">
                    {children}
                  </blockquote>
                ),
                h1: ({ children }) => (
                  <h1 className="text-xl font-bold mb-2">{children}</h1>
                ),
                h2: ({ children }) => (
                  <h2 className="text-lg font-bold mb-2">{children}</h2>
                ),
                h3: ({ children }) => (
                  <h3 className="text-base font-bold mb-2">{children}</h3>
                ),
              }}
            >
              {content}
            </ReactMarkdown>
            {hasEvidence && (
              <div className="mt-3 pt-3 border-t border-gray-200">
                <button
                  onClick={() => onViewEvidence(analysisSummary.chunk_ids)}
                  className="text-blue-600 hover:text-blue-800 text-sm font-medium underline"
                >
                  View Evidence
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
