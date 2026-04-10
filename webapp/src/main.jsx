import React, { Component } from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

// ── Top-level ErrorBoundary ────────────────────────────────────────────────
// Catches ALL render errors including those inside App itself.
// Shows exact error message on screen instead of blank white page.

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error: error.message || String(error) };
  }

  render() {
    if (this.state.error) {
      return (
        <div style={{
          display: 'flex', flexDirection: 'column',
          alignItems: 'center', justifyContent: 'center',
          height: '100vh', padding: '20px',
          fontFamily: 'system-ui', textAlign: 'center',
          background: '#ffffff',
        }}>
          <div style={{ fontSize: 48, marginBottom: 16 }}>⚠️</div>
          <div style={{ fontSize: 16, color: '#1a1a1a',
                        marginBottom: 8, fontWeight: 600 }}>
            Произошла ошибка
          </div>
          <div style={{ fontSize: 12, color: '#999',
                        marginBottom: 24,
                        fontFamily: 'monospace',
                        background: '#f5f5f5',
                        padding: '8px 12px',
                        borderRadius: 8,
                        maxWidth: '100%',
                        wordBreak: 'break-all' }}>
            {this.state.error}
          </div>
          <button
            onClick={() => window.location.reload()}
            style={{
              background: '#FFCC00', border: 'none',
              borderRadius: 12, padding: '12px 24px',
              fontSize: 15, fontWeight: 600,
              cursor: 'pointer', color: '#1a1a1a',
            }}>
            Перезагрузить
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </React.StrictMode>
);
