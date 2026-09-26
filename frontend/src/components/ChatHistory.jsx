import React from 'react';

export default function ChatHistory({ history, onClear }) {
  if (!history || history.length === 0) {
    return null;
  }

  return (
    <div className="history-card">
      <div className="history-header">
        <h3 className="history-title">Conversation History</h3>
        <button type="button" className="btn-clear" onClick={onClear}>
          Clear History
        </button>
      </div>

      <div className="history-list">
        {history.map((msg, idx) => (
          <div
            key={idx}
            className={`history-item ${msg.role === 'user' ? 'history-user' : 'history-assistant'}`}
          >
            <div className="history-role-tag">
              {msg.role === 'user' ? 'You' : 'AI'}
            </div>
            <p className="history-content">{msg.content}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
