const _initData = window?.Telegram?.WebApp?.initData ?? '';

const _send = (level, msg, extra) => {
  try {
    fetch('/api/log', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Telegram-Init-Data': _initData,
      },
      body: JSON.stringify({ level, msg, extra }),
    }).catch(() => {});
  } catch {}
};

export const log = (msg, extra = {}, level = 'INFO') => {
  console.log(`[${level}] ${msg}`, extra);
  _send(level, msg, extra);
};

export const logError = (msg, extra = {}) => log(msg, extra, 'ERROR');
export const logGeo   = (msg, extra = {}) => log(msg, extra, 'GEO');
