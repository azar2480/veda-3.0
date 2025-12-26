import ChatMessage from './ChatMessage';

export default function ChatArea({ messages, messagesEndRef, sidebarOpen, agentSteps = [], onViewEvidence }) {
  return (
    <div className="flex-1 overflow-y-auto bg-[#F7F7F8] px-4 py-6 w-full">
      <div className={`${sidebarOpen ? 'max-w-4xl mx-auto' : 'max-w-none px-4'} space-y-6 w-full`}>
        {messages.length === 0 ? (
          <div className="text-center py-12">
            <h3 className="text-xl font-bold text-[#202123] mb-2">Welcome to Veda</h3>
            <p className="text-[#6B6C7B] mb-4">Ask questions about your documents</p>
          </div>
        ) : (
          messages.map((message) => (
            <ChatMessage 
              key={message.id + '-' + messages.indexOf(message)} 
              role={message.role} 
              content={message.content} 
              analysisSummary={message.analysisSummary}
              onViewEvidence={onViewEvidence}
            />
          ))
        )}
        {agentSteps.length > 0 && (
          <div className="agent-steps bg-white p-4 rounded-lg shadow-md">
            {agentSteps.map((step, index) => (
              <div key={index} className="step mb-2">
                <strong className="text-blue-600">{step.type.charAt(0).toUpperCase() + step.type.slice(1)}:</strong> {step.content}
              </div>
            ))}
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>
    </div>
  );
}
