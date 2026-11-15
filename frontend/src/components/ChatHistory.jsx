import React from 'react';

export default function ChatHistory({ history, onClear }) {
  if (!history || history.length === 0) {
    return null;
  }

  return (
    <div className="history-card glass-card">
      <div className="history-header">
        <h3 className="history-title gradient-text">Conversation History</h3>
        <button type="button" className="btn-clear btn-3d" onClick={onClear}>
          Clear History
        </button>
      </div>

      <div className="history-list">
        {history.map((msg, idx) => (
          <div
            key={idx}
            className={`history-item ${msg.role === 'user' ? 'history-user' : 'history-assistant'} glass-card`}
          >
            <div className="history-role-tag gradient-text">
              {msg.role === 'user' ? 'You' : 'AI'}
            </div>
            <p className="history-content">{msg.content}</p>
          </div>
        ))}
      </div>
    </div>
  );
}