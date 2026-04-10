import { useState, useEffect, useContext, createContext } from 'react';
import { Loader2, AlertCircle } from 'lucide-react';
import * as tgLib from './telegram';
import * as api from './api';
import ClientApp from './pages/ClientApp';
import { t, RTL_LANGS, LANGUAGES } from './i18n';

// ── i18n context ──────────────────────────────────────────────────────────

export const LangContext = createContext('en');

/** Returns a translate function bound to the current user language. */
export function useT() {
  const lang = useContext(LangContext);
  return (key) => t(key, lang);
}

/** Detect the UI language for unauthenticated screens from Telegram. */
function _detectTgLang() {
  const code = (
    window.Telegram?.WebApp?.initDataUnsafe?.user?.language_code || 'en'
  ).split('-')[0].toLowerCase();
  return LANGUAGES[code] ? code : 'en';
}

// ── Onboarding screen shown to users not in the bot yet ───────────────────

function OnboardingScreen() {
  const lang = _detectTgLang();
  return (
    <div style={styles.centered}>
      <div style={styles.onboardCard}>
        <AlertCircle size={48} color="var(--accent)" style={{ marginBottom: 20 }} />
        <h2 style={styles.onboardTitle}>{t('welcome', lang)}</h2>
        <p style={styles.onboardText}>{t('onboard_text', lang)}</p>
        <button style={styles.closeBtn} onClick={tgLib.close}>
          {t('close', lang)}
        </button>
      </div>
    </div>
  );
}

// ── Error screen ──────────────────────────────────────────────────────────

function ErrorScreen({ message }) {
  const lang = _detectTgLang();
  return (
    <div style={styles.centered}>
      <AlertCircle size={40} color="var(--accent-danger)" />
      <p style={{ marginTop: 16, color: 'var(--text-secondary)', textAlign: 'center', padding: '0 32px' }}>
        {message || t('err_load_data', lang)}
      </p>
      <button style={{ ...styles.closeBtn, marginTop: 24 }} onClick={() => window.location.reload()}>
        {t('retry', lang)}
      </button>
    </div>
  );
}

// ── Root component ────────────────────────────────────────────────────────

export default function App() {
  const [phase,    setPhase]    = useState('loading'); // loading | ready | onboarding | error
  const [userData, setUserData] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    tgLib.ready();
    tgLib.applyTheme();

    const tgUserId = tgLib.getUserId();
    const userId   = tgUserId ?? import.meta.env.VITE_DEV_USER_ID ?? null;

    if (!userId) {
      setPhase('onboarding');
      return;
    }

    api.getUser(userId)
      .then((user) => {
        // Guard: API might return null or unexpected format
        if (!user || typeof user !== 'object') {
          setPhase('onboarding');
          return;
        }
        setUserData(user);
        setPhase('ready');
      })
      .catch((err) => {
        if (err?.response?.status === 404) setPhase('onboarding');
        else {
          setErrorMsg(t('err_load_data', _detectTgLang()));
          setPhase('error');
        }
      });
  }, []);

  if (phase === 'loading')    return <div style={styles.centered}><Loader2 size={40} color="var(--accent)" className="spin" /></div>;
  if (phase === 'error')      return <ErrorScreen message={errorMsg} />;
  if (phase === 'onboarding') return <OnboardingScreen />;

  // phase === 'ready'
  const userId = userData?.tg_id;
  const lang   = userData?.language ?? 'en';

  // Apply RTL for Arabic / Farsi
  if (RTL_LANGS.has(lang)) {
    document.documentElement.setAttribute('dir', 'rtl');
  } else {
    document.documentElement.setAttribute('dir', 'ltr');
  }

  return (
    <LangContext.Provider value={lang}>
      <ClientApp userId={userId} user={userData} lang={lang} />
    </LangContext.Provider>
  );
}

// ── Styles ─────────────────────────────────────────────────────────────────

const styles = {
  centered: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    width: '100vw',
    height: '100vh',
    background: 'var(--bg-primary)',
  },
  onboardCard: {
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 'var(--radius)',
    padding: '40px 32px',
    maxWidth: 320,
    textAlign: 'center',
  },
  onboardTitle: {
    fontSize: 22,
    fontWeight: 700,
    marginBottom: 12,
    color: 'var(--text-primary)',
  },
  onboardText: {
    fontSize: 15,
    lineHeight: 1.6,
    color: 'var(--text-secondary)',
    marginBottom: 24,
  },
  closeBtn: {
    background: 'var(--accent)',
    color: '#1a1a1a',
    border: 'none',
    borderRadius: 12,
    padding: '12px 32px',
    fontSize: 15,
    fontWeight: 600,
    cursor: 'pointer',
  },
};
