/**
 * Thin wrapper around the Telegram WebApp JS API.
 * window.Telegram.WebApp is injected by the SDK script in index.html.
 *
 * All access is fully defensive: initDataUnsafe / user / id may be absent
 * on older Telegram clients or in plain-browser testing.
 */

/** Safely get the WebApp object (may be undefined in plain browser). */
function getTg() {
  try {
    return (window.Telegram && window.Telegram.WebApp) || null;
  } catch {
    return null;
  }
}

/** Notify Telegram the app is ready and expand to full height. */
export function ready() {
  try {
    const tg = getTg();
    if (tg && typeof tg.ready === 'function')  tg.ready();
    if (tg && typeof tg.expand === 'function') tg.expand();
  } catch { /* ignore */ }
}

/** Raw user object from initDataUnsafe, or null. */
export function getUser() {
  try {
    const tg       = getTg();
    const initData = (tg && tg.initDataUnsafe) ? tg.initDataUnsafe : {};
    const user     = (initData && initData.user) ? initData.user : null;
    return user;
  } catch {
    return null;
  }
}

/** Telegram user ID (number), or null. */
export function getUserId() {
  try {
    const user = getUser();
    const id   = (user && user.id != null) ? user.id : null;
    return id;
  } catch {
    return null;
  }
}

/** Close the WebApp. */
export function close() {
  try {
    const tg = getTg();
    if (tg && typeof tg.close === 'function') tg.close();
  } catch { /* ignore */ }
}

/** Show a native Telegram alert (async). */
export function showAlert(text) {
  return new Promise((resolve) => {
    try {
      const tg = getTg();
      if (tg && typeof tg.showAlert === 'function') {
        tg.showAlert(text, resolve);
        return;
      }
    } catch { /* fall through */ }
    window.alert(text);
    resolve();
  });
}

/** Show a native Telegram confirm dialog (async, returns boolean). */
export function showConfirm(text) {
  return new Promise((resolve) => {
    try {
      const tg = getTg();
      if (tg && typeof tg.showConfirm === 'function') {
        tg.showConfirm(text, resolve);
        return;
      }
    } catch { /* fall through */ }
    resolve(window.confirm(text));
  });
}

/**
 * Configure the Telegram Main Button.
 * Pass null for onClick to hide it.
 */
export function setMainButton(text, onClick) {
  try {
    const tg = getTg();
    if (!tg || !tg.MainButton) return;

    try { tg.MainButton.offClick(); } catch { /* older clients may not have offClick */ }

    if (onClick === null) {
      try { tg.MainButton.hide(); } catch { /* ignore */ }
      return;
    }

    if (typeof tg.MainButton.setText    === 'function') tg.MainButton.setText(text);
    if (typeof tg.MainButton.onClick    === 'function') tg.MainButton.onClick(onClick);
    if (typeof tg.MainButton.show       === 'function') tg.MainButton.show();
    if (typeof tg.MainButton.enable     === 'function') tg.MainButton.enable();
  } catch { /* ignore */ }
}

export function hideMainButton() {
  try {
    const tg = getTg();
    if (tg && tg.MainButton && typeof tg.MainButton.hide === 'function') {
      tg.MainButton.hide();
    }
  } catch { /* ignore */ }
}

/** Apply Telegram color scheme — sets background/header if the methods exist. */
export function applyTheme() {
  try {
    const tg = getTg();
    if (!tg || !tg.themeParams) return;
    if (typeof tg.setBackgroundColor === 'function') tg.setBackgroundColor('#0f0f1a');
    if (typeof tg.setHeaderColor     === 'function') tg.setHeaderColor('#0f0f1a');
  } catch { /* ignore */ }
}
