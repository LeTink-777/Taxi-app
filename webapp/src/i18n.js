/**
 * TaxiBot WebApp — internationalisation
 *
 * Usage:
 *   import { t, formatPrice, LANGUAGES, RTL_LANGS } from './i18n';
 *   const text = t('order_new', 'ru');
 *   const price = formatPrice(350, 'en');  // "$3.85"
 */

// ── Language registry ────────────────────────────────────────────────────────
export const LANGUAGES = {
  ru: { flag: '🇷🇺', name: 'Русский' },
  en: { flag: '🇬🇧', name: 'English' },
  de: { flag: '🇩🇪', name: 'Deutsch' },
  fr: { flag: '🇫🇷', name: 'Français' },
  es: { flag: '🇪🇸', name: 'Español' },
  it: { flag: '🇮🇹', name: 'Italiano' },
  pt: { flag: '🇵🇹', name: 'Português' },
  nl: { flag: '🇳🇱', name: 'Nederlands' },
  pl: { flag: '🇵🇱', name: 'Polski' },
  uk: { flag: '🇺🇦', name: 'Українська' },
  be: { flag: '🇧🇾', name: 'Беларуская' },
  kk: { flag: '🇰🇿', name: 'Қазақша' },
  uz: { flag: '🇺🇿', name: 'Oʻzbekcha' },
  ka: { flag: '🇬🇪', name: 'ქართული' },
  hy: { flag: '🇦🇲', name: 'Հայերեն' },
  ro: { flag: '🇷🇴', name: 'Română' },
  sv: { flag: '🇸🇪', name: 'Svenska' },
  tr: { flag: '🇹🇷', name: 'Türkçe' },
  az: { flag: '🇦🇿', name: 'Azərbaycan' },
  zh: { flag: '🇨🇳', name: '中文' },
  ja: { flag: '🇯🇵', name: '日本語' },
  ko: { flag: '🇰🇷', name: '한국어' },
  hi: { flag: '🇮🇳', name: 'हिन्दी' },
  id: { flag: '🇮🇩', name: 'Indonesia' },
  th: { flag: '🇹🇭', name: 'ภาษาไทย' },
  vi: { flag: '🇻🇳', name: 'Tiếng Việt' },
  tl: { flag: '🇵🇭', name: 'Filipino' },
  ar: { flag: '🇸🇦', name: 'العربية' },
  fa: { flag: '🇮🇷', name: 'فارسی' },
  ha: { flag: '🇳🇬', name: 'Hausa' },
};

/** Languages that require right-to-left layout */
export const RTL_LANGS = new Set(['ar', 'fa']);

// ── Currency config ──────────────────────────────────────────────────────────
// Keyed by language code for backward-compatibility
const CURRENCIES_BY_LANG = {
  ru: { symbol: '₽',    code: 'RUB', rate: 1       },
  en: { symbol: '$',    code: 'USD', rate: 0.0118  },
  de: { symbol: '€',    code: 'EUR', rate: 0.0108  },
  fr: { symbol: '€',    code: 'EUR', rate: 0.0108  },
  es: { symbol: '€',    code: 'EUR', rate: 0.0108  },
  it: { symbol: '€',    code: 'EUR', rate: 0.0108  },
  pt: { symbol: 'R$',   code: 'BRL', rate: 0.058   },
  nl: { symbol: '€',    code: 'EUR', rate: 0.0108  },
  pl: { symbol: 'zł',   code: 'PLN', rate: 0.043   },
  uk: { symbol: '₴',    code: 'UAH', rate: 0.42    },
  be: { symbol: 'Br',   code: 'BYN', rate: 0.033   },
  kk: { symbol: '₸',    code: 'KZT', rate: 5.1     },
  uz: { symbol: 'soʻm', code: 'UZS', rate: 136     },
  ka: { symbol: '₾',    code: 'GEL', rate: 0.029   },
  hy: { symbol: '֏',    code: 'AMD', rate: 4.3     },
  ro: { symbol: 'lei',  code: 'RON', rate: 0.050   },
  sv: { symbol: 'kr',   code: 'SEK', rate: 0.11    },
  tr: { symbol: '₺',    code: 'TRY', rate: 0.38    },
  az: { symbol: '₼',    code: 'AZN', rate: 0.019   },
  zh: { symbol: '¥',    code: 'CNY', rate: 0.085   },
  ja: { symbol: '¥',    code: 'JPY', rate: 1.72    },
  ko: { symbol: '₩',    code: 'KRW', rate: 15.2    },
  hi: { symbol: '₹',    code: 'INR', rate: 0.98    },
  id: { symbol: 'Rp',   code: 'IDR', rate: 182     },
  th: { symbol: '฿',    code: 'THB', rate: 0.39    },
  vi: { symbol: '₫',    code: 'VND', rate: 270     },
  tl: { symbol: '₱',    code: 'PHP', rate: 0.63    },
  ar: { symbol: 'ر.س',  code: 'SAR', rate: 0.044   },
  fa: { symbol: '﷼',    code: 'IRR', rate: 465     },
  ha: { symbol: '₦',    code: 'NGN', rate: 17.5    },
};

// Keyed by ISO currency code — used when user has a chosen currency
export const CURRENCIES_BY_CODE = {
  RUB: { symbol: '₽',    rate: 1       },
  USD: { symbol: '$',    rate: 0.0118  },
  EUR: { symbol: '€',    rate: 0.0108  },
  GBP: { symbol: '£',    rate: 0.0092  },
  CHF: { symbol: 'Fr',   rate: 0.0100  },
  JPY: { symbol: '¥',    rate: 1.72    },
  CNY: { symbol: '¥',    rate: 0.085   },
  KRW: { symbol: '₩',    rate: 15.2    },
  UAH: { symbol: '₴',    rate: 0.42    },
  TRY: { symbol: '₺',    rate: 0.38    },
  INR: { symbol: '₹',    rate: 0.98    },
  IDR: { symbol: 'Rp',   rate: 182     },
  BRL: { symbol: 'R$',   rate: 0.058   },
  AED: { symbol: 'د.إ',  rate: 0.043   },
  SAR: { symbol: 'ر.س',  rate: 0.044   },
  KZT: { symbol: '₸',    rate: 5.1     },
  THB: { symbol: '฿',    rate: 0.39    },
  VND: { symbol: '₫',    rate: 270     },
  PLN: { symbol: 'zł',   rate: 0.043   },
  BYN: { symbol: 'Br',   rate: 0.033   },
  UZS: { symbol: 'soʻm', rate: 136     },
  GEL: { symbol: '₾',    rate: 0.029   },
  AMD: { symbol: '֏',    rate: 4.3     },
  RON: { symbol: 'lei',  rate: 0.050   },
  SEK: { symbol: 'kr',   rate: 0.11    },
  AZN: { symbol: '₼',    rate: 0.019   },
  IRR: { symbol: '﷼',    rate: 465     },
  NGN: { symbol: '₦',    rate: 17.5    },
  PHP: { symbol: '₱',    rate: 0.63    },
};

/**
 * Convert a price in rubles to a currency string.
 * Accepts either a language code (e.g. 'ru') or a currency code (e.g. 'RUB').
 * @param {number} priceRub
 * @param {string} langOrCode
 * @returns {string}  e.g. "350 ₽" | "$3.85" | "35 €"
 */
export function formatPrice(priceRub, currencyCode) {
  if (priceRub == null || priceRub === '') return '—';
  // RUB — no conversion needed
  if (!currencyCode || currencyCode === 'RUB') {
    return `${Math.round(priceRub)} ₽`;
  }
  // Known currency code
  const cur = CURRENCIES_BY_CODE[currencyCode];
  if (cur) {
    return `${Math.round(priceRub * cur.rate)} ${cur.symbol}`;
  }
  // Fall back: treat as language code
  const byLang = CURRENCIES_BY_LANG[currencyCode] ?? CURRENCIES_BY_LANG['en'];
  return `${Math.round(priceRub * byLang.rate)} ${byLang.symbol}`;
}

// ── Translations ──────────────────────────────────────────────────────────────
const TEXTS = {
  ru: {
    welcome:         'Добро пожаловать!',
    choose_city:     'В каком городе вы находитесь?',
    order_new:       'Заказать поездку',
    history:         'История поездок',
    profile:         'Профиль',
    switch_mode:     'Переключить режим',
    go_online:       'Выйти на линию',
    go_offline:      'Завершить смену',
    active_order:    'Активный заказ',
    my_trips:        'Мои поездки',
    order_placed:    'Заказ размещён. Ищем водителя...',
    driver_found:    'Водитель найден!',
    trip_done:       'Поездка завершена. Спасибо!',
    cancel_order:    'Отменить заказ',
    problem:         'Проблема',
    pay_cash:        'Наличные',
    pay_bank:        'Перевод',
    pay_crypto:      'USDT',
    pay_stars:       'Stars',
    from:            'Откуда',
    to:              'Куда',
    price:           'Стоимость',
    distance:        'Расстояние',
    duration:        'Время в пути',
    confirm:         'Подтвердить',
    back:            'Назад',
    settings:        'Настройки',
    change_language: '🌍 Сменить язык',
    change_city:     'Сменить город',
    blocked:         'Вы временно заблокированы',
    no_drivers:      'Свободных водителей нет',
    order_cancelled: 'Заказ отменён',
    sos:             'Опасная ситуация',
    support:         'Поддержка',
    intercity:       'Межгород',
    economy:         'Эконом',
    comfort:         'Комфорт',
    business:        'Бизнес',
    driver_arriving: 'Водитель едет к вам',
    trip_started:    'Поездка началась',
    rate_per_km:     'за км',
    minutes:         'мин',
    km:              'км',
    no_active_order: 'Нет активного заказа',
    enter_from:      'Введите адрес подачи',
    enter_to:        'Введите адрес назначения',
    searching:       'Ищем водителя...',
    driver_mode:     'Режим: Водитель',
    client_mode:     'Режим: Клиент',
    order_ride:      'Заказать',
    pending_payment: 'Ожидание оплаты',
    open_map:        'Открыть карту',
  },
  en: {
    welcome:         'Welcome!',
    choose_city:     'What city are you in?',
    order_new:       'Order a ride',
    history:         'Trip history',
    profile:         'Profile',
    switch_mode:     'Switch mode',
    go_online:       'Go online',
    go_offline:      'End shift',
    active_order:    'Active order',
    my_trips:        'My trips',
    order_placed:    'Order placed. Looking for driver...',
    driver_found:    'Driver found!',
    trip_done:       'Trip completed. Thank you!',
    cancel_order:    'Cancel order',
    problem:         'Problem',
    pay_cash:        'Cash',
    pay_bank:        'Bank transfer',
    pay_crypto:      'USDT',
    pay_stars:       'Stars',
    from:            'From',
    to:              'To',
    price:           'Price',
    distance:        'Distance',
    duration:        'Travel time',
    confirm:         'Confirm',
    back:            'Back',
    settings:        'Settings',
    change_language: '🌍 Change language',
    change_city:     'Change city',
    blocked:         'You are temporarily blocked',
    no_drivers:      'No drivers available',
    order_cancelled: 'Order cancelled',
    sos:             'Emergency',
    support:         'Support',
    intercity:       'Intercity',
    economy:         'Economy',
    comfort:         'Comfort',
    business:        'Business',
    driver_arriving: 'Driver is on the way',
    trip_started:    'Trip started',
    rate_per_km:     'per km',
    minutes:         'min',
    km:              'km',
    no_active_order: 'No active order',
    enter_from:      'Enter pickup address',
    enter_to:        'Enter destination',
    searching:       'Looking for a driver...',
    driver_mode:     'Driver mode',
    client_mode:     'Passenger mode',
    order_ride:      'Order',
    pending_payment: 'Awaiting payment',
    open_map:        'Open map',
  },
  de: {
    welcome: 'Willkommen!', choose_city: 'In welcher Stadt befinden Sie sich?',
    order_new: 'Fahrt bestellen', history: 'Fahrtenverlauf', profile: 'Profil',
    switch_mode: 'Modus wechseln', go_online: 'Online gehen', go_offline: 'Schicht beenden',
    active_order: 'Aktive Bestellung', my_trips: 'Meine Fahrten',
    order_placed: 'Bestellung aufgegeben. Suche Fahrer...',
    driver_found: 'Fahrer gefunden!', trip_done: 'Fahrt abgeschlossen. Danke!',
    cancel_order: 'Bestellung stornieren', problem: 'Problem',
    pay_cash: 'Bargeld', pay_bank: 'Überweisung', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'Von', to: 'Nach', price: 'Preis', distance: 'Entfernung', duration: 'Reisezeit',
    confirm: 'Bestätigen', back: 'Zurück', settings: 'Einstellungen',
    change_language: '🌍 Sprache ändern', change_city: 'Stadt ändern',
    blocked: 'Sie sind vorübergehend gesperrt', no_drivers: 'Keine Fahrer verfügbar',
    order_cancelled: 'Bestellung storniert', sos: 'Notfall', support: 'Support',
    intercity: 'Fernstrecke', economy: 'Economy', comfort: 'Komfort', business: 'Business',
    driver_arriving: 'Fahrer ist unterwegs', trip_started: 'Fahrt begonnen',
    rate_per_km: 'pro km', minutes: 'Min', km: 'km',
    no_active_order: 'Kein aktiver Auftrag', enter_from: 'Abholadresse eingeben',
    enter_to: 'Ziel eingeben', searching: 'Suche Fahrer...',
    driver_mode: 'Fahrermodus', client_mode: 'Fahrgastmodus',
    order_ride: 'Bestellen', pending_payment: 'Warte auf Zahlung', open_map: 'Karte öffnen',
  },
  fr: {
    welcome: 'Bienvenue !', choose_city: 'Dans quelle ville êtes-vous ?',
    order_new: 'Commander une course', history: 'Historique', profile: 'Profil',
    switch_mode: 'Changer de mode', go_online: 'Passer en ligne', go_offline: 'Terminer le service',
    active_order: 'Commande active', my_trips: 'Mes courses',
    order_placed: 'Commande passée. Recherche d\'un chauffeur...',
    driver_found: 'Chauffeur trouvé !', trip_done: 'Course terminée. Merci !',
    cancel_order: 'Annuler', problem: 'Problème',
    pay_cash: 'Espèces', pay_bank: 'Virement', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'De', to: 'À', price: 'Prix', distance: 'Distance', duration: 'Temps de trajet',
    confirm: 'Confirmer', back: 'Retour', settings: 'Paramètres',
    change_language: '🌍 Changer la langue', change_city: 'Changer de ville',
    blocked: 'Vous êtes temporairement bloqué', no_drivers: 'Aucun chauffeur',
    order_cancelled: 'Commande annulée', sos: 'Urgence', support: 'Assistance',
    intercity: 'Interurbain', economy: 'Économie', comfort: 'Confort', business: 'Affaires',
    driver_arriving: 'Chauffeur en route', trip_started: 'Course commencée',
    rate_per_km: 'par km', minutes: 'min', km: 'km',
    no_active_order: 'Pas de commande active', enter_from: 'Adresse de départ',
    enter_to: 'Destination', searching: 'Recherche chauffeur...',
    driver_mode: 'Mode chauffeur', client_mode: 'Mode passager',
    order_ride: 'Commander', pending_payment: 'En attente de paiement', open_map: 'Ouvrir la carte',
  },
  es: {
    welcome: '¡Bienvenido!', choose_city: '¿En qué ciudad estás?',
    order_new: 'Pedir un viaje', history: 'Historial', profile: 'Perfil',
    switch_mode: 'Cambiar modo', go_online: 'Conectarse', go_offline: 'Finalizar turno',
    active_order: 'Pedido activo', my_trips: 'Mis viajes',
    order_placed: 'Pedido realizado. Buscando conductor...',
    driver_found: '¡Conductor encontrado!', trip_done: '¡Viaje completado. Gracias!',
    cancel_order: 'Cancelar', problem: 'Problema',
    pay_cash: 'Efectivo', pay_bank: 'Transferencia', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'Desde', to: 'Hasta', price: 'Precio', distance: 'Distancia', duration: 'Tiempo',
    confirm: 'Confirmar', back: 'Volver', settings: 'Ajustes',
    change_language: '🌍 Cambiar idioma', change_city: 'Cambiar ciudad',
    blocked: 'Estás temporalmente bloqueado', no_drivers: 'Sin conductores',
    order_cancelled: 'Pedido cancelado', sos: 'Emergencia', support: 'Soporte',
    intercity: 'Interurbano', economy: 'Económico', comfort: 'Confort', business: 'Negocios',
    driver_arriving: 'Conductor en camino', trip_started: 'Viaje iniciado',
    rate_per_km: 'por km', minutes: 'min', km: 'km',
    no_active_order: 'Sin pedido activo', enter_from: 'Dirección de salida',
    enter_to: 'Destino', searching: 'Buscando conductor...',
    driver_mode: 'Modo conductor', client_mode: 'Modo pasajero',
    order_ride: 'Pedir', pending_payment: 'Esperando pago', open_map: 'Abrir mapa',
  },
  it: {
    welcome: 'Benvenuto!', choose_city: 'In quale città ti trovi?',
    order_new: 'Prenota una corsa', history: 'Storico', profile: 'Profilo',
    switch_mode: 'Cambia modalità', go_online: 'Vai online', go_offline: 'Termina turno',
    active_order: 'Ordine attivo', my_trips: 'Le mie corse',
    order_placed: 'Ordine effettuato. Ricerca autista...',
    driver_found: 'Autista trovato!', trip_done: 'Corsa completata. Grazie!',
    cancel_order: 'Annulla', problem: 'Problema',
    pay_cash: 'Contanti', pay_bank: 'Bonifico', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'Da', to: 'A', price: 'Prezzo', distance: 'Distanza', duration: 'Tempo',
    confirm: 'Conferma', back: 'Indietro', settings: 'Impostazioni',
    change_language: '🌍 Cambia lingua', change_city: 'Cambia città',
    blocked: 'Sei temporaneamente bloccato', no_drivers: 'Nessun autista',
    order_cancelled: 'Ordine annullato', sos: 'Emergenza', support: 'Supporto',
    intercity: 'Intercity', economy: 'Economy', comfort: 'Comfort', business: 'Business',
    driver_arriving: 'Autista in arrivo', trip_started: 'Corsa iniziata',
    rate_per_km: 'per km', minutes: 'min', km: 'km',
    no_active_order: 'Nessun ordine attivo', enter_from: 'Indirizzo di partenza',
    enter_to: 'Destinazione', searching: 'Ricerca autista...',
    driver_mode: 'Modalità autista', client_mode: 'Modalità passeggero',
    order_ride: 'Prenota', pending_payment: 'In attesa di pagamento', open_map: 'Apri mappa',
  },
  pt: {
    welcome: 'Bem-vindo!', choose_city: 'Em que cidade você está?',
    order_new: 'Pedir uma corrida', history: 'Histórico', profile: 'Perfil',
    switch_mode: 'Mudar modo', go_online: 'Ficar online', go_offline: 'Encerrar turno',
    active_order: 'Pedido ativo', my_trips: 'Minhas corridas',
    order_placed: 'Pedido realizado. Procurando motorista...',
    driver_found: 'Motorista encontrado!', trip_done: 'Corrida concluída. Obrigado!',
    cancel_order: 'Cancelar', problem: 'Problema',
    pay_cash: 'Dinheiro', pay_bank: 'Transferência', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'De', to: 'Para', price: 'Preço', distance: 'Distância', duration: 'Tempo',
    confirm: 'Confirmar', back: 'Voltar', settings: 'Configurações',
    change_language: '🌍 Mudar idioma', change_city: 'Mudar cidade',
    blocked: 'Você está temporariamente bloqueado', no_drivers: 'Sem motoristas',
    order_cancelled: 'Pedido cancelado', sos: 'Emergência', support: 'Suporte',
    intercity: 'Intercidade', economy: 'Econômico', comfort: 'Conforto', business: 'Executivo',
    driver_arriving: 'Motorista a caminho', trip_started: 'Corrida iniciada',
    rate_per_km: 'por km', minutes: 'min', km: 'km',
    no_active_order: 'Nenhum pedido ativo', enter_from: 'Endereço de partida',
    enter_to: 'Destino', searching: 'Procurando motorista...',
    driver_mode: 'Modo motorista', client_mode: 'Modo passageiro',
    order_ride: 'Pedir', pending_payment: 'Aguardando pagamento', open_map: 'Abrir mapa',
  },
  uk: {
    welcome: 'Ласкаво просимо!', choose_city: 'У якому місті ви знаходитесь?',
    order_new: 'Замовити поїздку', history: 'Історія поїздок', profile: 'Профіль',
    switch_mode: 'Переключити режим', go_online: 'Вийти на лінію', go_offline: 'Завершити зміну',
    active_order: 'Активне замовлення', my_trips: 'Мої поїздки',
    order_placed: 'Замовлення розміщено. Шукаємо водія...',
    driver_found: 'Водія знайдено!', trip_done: 'Поїздку завершено. Дякуємо!',
    cancel_order: 'Скасувати', problem: 'Проблема',
    pay_cash: 'Готівка', pay_bank: 'Переказ', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'Звідки', to: 'Куди', price: 'Вартість', distance: 'Відстань', duration: 'Час у дорозі',
    confirm: 'Підтвердити', back: 'Назад', settings: 'Налаштування',
    change_language: '🌍 Змінити мову', change_city: 'Змінити місто',
    blocked: 'Вас тимчасово заблоковано', no_drivers: 'Немає вільних водіїв',
    order_cancelled: 'Замовлення скасовано', sos: 'Небезпечна ситуація', support: 'Підтримка',
    intercity: 'Міжмісто', economy: 'Економ', comfort: 'Комфорт', business: 'Бізнес',
    driver_arriving: 'Водій їде до вас', trip_started: 'Поїздку розпочато',
    rate_per_km: 'за км', minutes: 'хв', km: 'км',
    no_active_order: 'Немає активного замовлення', enter_from: 'Введіть адресу подачі',
    enter_to: 'Введіть адресу призначення', searching: 'Шукаємо водія...',
    driver_mode: 'Режим водія', client_mode: 'Режим пасажира',
    order_ride: 'Замовити', pending_payment: 'Очікування оплати', open_map: 'Відкрити карту',
  },
  tr: {
    welcome: 'Hoş geldiniz!', choose_city: 'Hangi şehirdesiniz?',
    order_new: 'Yolculuk sipariş et', history: 'Geçmiş', profile: 'Profil',
    switch_mode: 'Mod değiştir', go_online: 'Çevrimiçi ol', go_offline: 'Vardiyayı bitir',
    active_order: 'Aktif sipariş', my_trips: 'Yolculuklarım',
    order_placed: 'Sipariş verildi. Sürücü aranıyor...',
    driver_found: 'Sürücü bulundu!', trip_done: 'Yolculuk tamamlandı. Teşekkürler!',
    cancel_order: 'İptal et', problem: 'Sorun',
    pay_cash: 'Nakit', pay_bank: 'Transfer', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'Nereden', to: 'Nereye', price: 'Fiyat', distance: 'Mesafe', duration: 'Süre',
    confirm: 'Onayla', back: 'Geri', settings: 'Ayarlar',
    change_language: '🌍 Dil değiştir', change_city: 'Şehir değiştir',
    blocked: 'Geçici olarak engellendiniz', no_drivers: 'Müsait sürücü yok',
    order_cancelled: 'Sipariş iptal edildi', sos: 'Acil durum', support: 'Destek',
    intercity: 'Şehirlerarası', economy: 'Ekonomi', comfort: 'Konfor', business: 'Business',
    driver_arriving: 'Sürücü yolda', trip_started: 'Yolculuk başladı',
    rate_per_km: 'km başına', minutes: 'dak', km: 'km',
    no_active_order: 'Aktif sipariş yok', enter_from: 'Alış adresi girin',
    enter_to: 'Hedef girin', searching: 'Sürücü aranıyor...',
    driver_mode: 'Sürücü modu', client_mode: 'Yolcu modu',
    order_ride: 'Sipariş ver', pending_payment: 'Ödeme bekleniyor', open_map: 'Haritayı aç',
  },
  zh: {
    welcome: '欢迎！', choose_city: '您在哪个城市？',
    order_new: '预订行程', history: '行程记录', profile: '个人资料',
    switch_mode: '切换模式', go_online: '上线', go_offline: '下线',
    active_order: '当前订单', my_trips: '我的行程',
    order_placed: '订单已提交，正在寻找司机...', driver_found: '已找到司机！',
    trip_done: '行程完成。谢谢！', cancel_order: '取消', problem: '问题',
    pay_cash: '现金', pay_bank: '银行转账', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: '出发', to: '到达', price: '价格', distance: '距离', duration: '时间',
    confirm: '确认', back: '返回', settings: '设置',
    change_language: '🌍 更改语言', change_city: '更改城市',
    blocked: '您已被暂时封禁', no_drivers: '暂无司机', order_cancelled: '订单已取消',
    sos: '紧急', support: '客服', intercity: '城际',
    economy: '经济型', comfort: '舒适型', business: '商务型',
    driver_arriving: '司机正在赶来', trip_started: '行程已开始',
    rate_per_km: '每公里', minutes: '分钟', km: '公里',
    no_active_order: '无活动订单', enter_from: '输入出发地', enter_to: '输入目的地',
    searching: '寻找司机中...', driver_mode: '司机模式', client_mode: '乘客模式',
    order_ride: '预订', pending_payment: '等待付款', open_map: '打开地图',
  },
  ar: {
    welcome: 'مرحباً!', choose_city: 'في أي مدينة أنت؟',
    order_new: 'احجز رحلة', history: 'السجل', profile: 'الملف',
    switch_mode: 'تبديل', go_online: 'ابدأ', go_offline: 'إنهاء',
    active_order: 'الطلب النشط', my_trips: 'رحلاتي',
    order_placed: 'تم الطلب. جارٍ البحث...', driver_found: 'تم العثور على سائق!',
    trip_done: 'اكتملت الرحلة. شكراً!', cancel_order: 'إلغاء', problem: 'مشكلة',
    pay_cash: 'نقداً', pay_bank: 'تحويل', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'من', to: 'إلى', price: 'السعر', distance: 'المسافة', duration: 'الوقت',
    confirm: 'تأكيد', back: 'رجوع', settings: 'الإعدادات',
    change_language: '🌍 تغيير اللغة', change_city: 'تغيير المدينة',
    blocked: 'أنت محظور مؤقتاً', no_drivers: 'لا يوجد سائقون',
    order_cancelled: 'تم الإلغاء', sos: 'طارئ', support: 'الدعم',
    intercity: 'بين المدن', economy: 'اقتصادي', comfort: 'مريح', business: 'أعمال',
    driver_arriving: 'السائق في الطريق', trip_started: 'بدأت الرحلة',
    rate_per_km: 'لكل كم', minutes: 'دقيقة', km: 'كم',
    no_active_order: 'لا يوجد طلب نشط', enter_from: 'أدخل نقطة الانطلاق',
    enter_to: 'أدخل الوجهة', searching: 'جارٍ البحث...',
    driver_mode: 'وضع السائق', client_mode: 'وضع الراكب',
    order_ride: 'احجز', pending_payment: 'بانتظار الدفع', open_map: 'فتح الخريطة',
  },
  fa: {
    welcome: 'خوش آمدید!', choose_city: 'در کدام شهر هستید؟',
    order_new: 'سفارش سفر', history: 'تاریخچه', profile: 'نمایه',
    switch_mode: 'تغییر حالت', go_online: 'آنلاین', go_offline: 'پایان شیفت',
    active_order: 'سفارش فعال', my_trips: 'سفرهای من',
    order_placed: 'سفارش داده شد. در حال جستجو...', driver_found: 'راننده پیدا شد!',
    trip_done: 'سفر تمام شد. ممنون!', cancel_order: 'لغو', problem: 'مشکل',
    pay_cash: 'نقد', pay_bank: 'انتقال', pay_crypto: 'USDT', pay_stars: 'Stars',
    from: 'از', to: 'تا', price: 'قیمت', distance: 'فاصله', duration: 'زمان',
    confirm: 'تأیید', back: 'برگشت', settings: 'تنظیمات',
    change_language: '🌍 تغییر زبان', change_city: 'تغییر شهر',
    blocked: 'شما موقتاً مسدود شده‌اید', no_drivers: 'راننده‌ای نیست',
    order_cancelled: 'لغو شد', sos: 'اضطراری', support: 'پشتیبانی',
    intercity: 'بین‌شهری', economy: 'اقتصادی', comfort: 'آسایش', business: 'تجاری',
    driver_arriving: 'راننده در راه است', trip_started: 'سفر شروع شد',
    rate_per_km: 'هر کیلومتر', minutes: 'دقیقه', km: 'کیلومتر',
    no_active_order: 'سفارشی وجود ندارد', enter_from: 'آدرس مبدا',
    enter_to: 'آدرس مقصد', searching: 'در حال جستجو...',
    driver_mode: 'حالت راننده', client_mode: 'حالت مسافر',
    order_ride: 'سفارش', pending_payment: 'انتظار پرداخت', open_map: 'باز کردن نقشه',
  },
};

// ── UI-specific extended keys ─────────────────────────────────────────────────
const _EXTRA = {
  ru: {
    where_to: 'Куда едем?', calculate_trip: 'Рассчитать поездку',
    placing: 'Размещаем…', i_am_home: 'Я дома',
    surge: 'Час пик', comfort_plus: 'Комфорт+',
    searching_driver: 'Ищем водителя', in_ride: 'В пути',
    err_place_order: 'Не удалось разместить заказ. Попробуйте ещё раз.',
    err_calculate: 'Не удалось рассчитать маршрут. Проверьте адреса.',
    err_cancel_order: 'Не удалось отменить заказ.',
    close: 'Закрыть', retry: 'Повторить',
    err_load_data: 'Не удалось загрузить данные. Проверьте соединение.',
    onboard_text: 'Чтобы использовать приложение, сначала запустите бота @TaxiBot и пройдите регистрацию.',
    mode_driver: 'Режим: Водитель', mode_client: 'Режим: Клиент',
    map_hint_a: 'Нажмите — место подачи', map_hint_b: 'Нажмите — место назначения',
    search_in_english_hint: '💡 Поиск работает на латинице и кириллице.',
    geo_required_title: 'Геолокация необходима',
    geo_required_body: 'Для работы водителем нужно разрешить доступ к геолокации в настройках браузера.',
    geo_retry_btn: 'Я разрешил — попробовать снова',
    geo_active: 'Геолокация активна',
    geo_inactive: 'Геолокация недоступна',
  },
  en: {
    where_to: 'Where to?', calculate_trip: 'Calculate route',
    placing: 'Placing…', i_am_home: "I'm home",
    surge: 'Surge', comfort_plus: 'Comfort+',
    searching_driver: 'Searching for driver', in_ride: 'In progress',
    err_place_order: 'Failed to place order. Please try again.',
    err_calculate: 'Failed to calculate route. Check addresses.',
    err_cancel_order: 'Failed to cancel order.',
    close: 'Close', retry: 'Retry',
    err_load_data: 'Failed to load data. Check connection.',
    onboard_text: 'To use the app, start @TaxiBot and complete registration.',
    mode_driver: 'Mode: Driver', mode_client: 'Mode: Client',
    map_hint_a: 'Tap — pickup point', map_hint_b: 'Tap — destination',
    search_in_english_hint: '💡 Tip: search addresses in English or local script for best results.',
    geo_required_title: 'Location required',
    geo_required_body: 'Location access is required to work as a driver. Please allow it in your browser settings.',
    geo_retry_btn: 'I allowed it — try again',
    geo_active: 'Location active',
    geo_inactive: 'Location unavailable',
  },
  de: {
    where_to: 'Wohin?', calculate_trip: 'Route berechnen',
    placing: 'Wird bestellt…', i_am_home: 'Ich bin zu Hause',
    surge: 'Stoßzeit', comfort_plus: 'Komfort+',
    searching_driver: 'Suche Fahrer', in_ride: 'Unterwegs',
    err_place_order: 'Bestellung fehlgeschlagen. Erneut versuchen.',
    err_calculate: 'Routenberechnung fehlgeschlagen.',
    err_cancel_order: 'Stornierung fehlgeschlagen.',
    close: 'Schließen', retry: 'Wiederholen',
    err_load_data: 'Daten konnten nicht geladen werden.',
    onboard_text: 'Starten Sie @TaxiBot und schließen Sie die Registrierung ab.',
    mode_driver: 'Modus: Fahrer', mode_client: 'Modus: Fahrgast',
    map_hint_a: 'Tippen — Abholort', map_hint_b: 'Tippen — Zielort',
    search_in_english_hint: '💡 Tipp: Adressen auf Englisch oder in Landesschrift eingeben.',
    geo_required_title: 'Standort erforderlich',
    geo_required_body: 'Standortzugriff ist erforderlich, um als Fahrer zu arbeiten. Bitte in den Browsereinstellungen erlauben.',
    geo_retry_btn: 'Ich habe es erlaubt — erneut versuchen',
    geo_active: 'Standort aktiv',
    geo_inactive: 'Standort nicht verfügbar',
  },
  fr: {
    where_to: 'Où allez-vous ?', calculate_trip: "Calculer l'itinéraire",
    placing: 'En cours…', i_am_home: 'Je suis rentré',
    surge: 'Heure de pointe', comfort_plus: 'Confort+',
    searching_driver: 'Recherche chauffeur', in_ride: 'En route',
    err_place_order: 'Échec de la commande. Réessayez.',
    err_calculate: "Impossible de calculer l'itinéraire.",
    err_cancel_order: "Impossible d'annuler.",
    close: 'Fermer', retry: 'Réessayer',
    err_load_data: 'Impossible de charger les données.',
    onboard_text: 'Démarrez @TaxiBot et complétez l\'inscription.',
    mode_driver: 'Mode : Chauffeur', mode_client: 'Mode : Passager',
    map_hint_a: 'Appuyez — point de départ', map_hint_b: 'Appuyez — destination',
    search_in_english_hint: '💡 Conseil : saisissez les adresses en anglais ou en écriture locale.',
    geo_required_title: 'Localisation requise',
    geo_required_body: "L'accès à la localisation est requis pour travailler comme chauffeur. Autorisez-le dans les paramètres du navigateur.",
    geo_retry_btn: "Je l'ai autorisé — réessayer",
    geo_active: 'Localisation active',
    geo_inactive: 'Localisation indisponible',
  },
  es: {
    where_to: '¿A dónde?', calculate_trip: 'Calcular ruta',
    placing: 'Haciendo pedido…', i_am_home: 'Ya llegué',
    surge: 'Hora punta', comfort_plus: 'Confort+',
    searching_driver: 'Buscando conductor', in_ride: 'En camino',
    err_place_order: 'Error al pedir. Inténtalo de nuevo.',
    err_calculate: 'Error al calcular la ruta.',
    err_cancel_order: 'Error al cancelar.',
    close: 'Cerrar', retry: 'Reintentar',
    err_load_data: 'Error al cargar datos.',
    onboard_text: 'Inicia @TaxiBot y completa el registro.',
    mode_driver: 'Modo: Conductor', mode_client: 'Modo: Pasajero',
    map_hint_a: 'Toca — punto de recogida', map_hint_b: 'Toca — destino',
    search_in_english_hint: '💡 Consejo: busca en inglés o escritura local para mejores resultados.',
    geo_required_title: 'Ubicación requerida',
    geo_required_body: 'Se requiere acceso a la ubicación para trabajar como conductor. Permítelo en la configuración del navegador.',
    geo_retry_btn: 'Lo permití — intentar de nuevo',
    geo_active: 'Ubicación activa',
    geo_inactive: 'Ubicación no disponible',
  },
  it: {
    where_to: 'Dove vai?', calculate_trip: 'Calcola percorso',
    placing: 'Prenotazione…', i_am_home: 'Sono a casa',
    surge: 'Ora di punta', comfort_plus: 'Comfort+',
    searching_driver: 'Ricerca autista', in_ride: 'In corso',
    err_place_order: 'Errore prenotazione. Riprova.',
    err_calculate: 'Impossibile calcolare il percorso.',
    err_cancel_order: 'Impossibile annullare.',
    close: 'Chiudi', retry: 'Riprova',
    err_load_data: 'Impossibile caricare i dati.',
    onboard_text: 'Avvia @TaxiBot e completa la registrazione.',
    mode_driver: 'Modalità: Autista', mode_client: 'Modalità: Passeggero',
    search_in_english_hint: '💡 Suggerimento: cerca indirizzi in inglese o nella scrittura locale.',
    geo_required_title: 'Posizione richiesta',
    geo_required_body: "L'accesso alla posizione è richiesto per lavorare come autista. Consentilo nelle impostazioni del browser.",
    geo_retry_btn: 'Ho consentito — riprova',
    geo_active: 'Posizione attiva',
    geo_inactive: 'Posizione non disponibile',
  },
  pt: {
    where_to: 'Para onde?', calculate_trip: 'Calcular rota',
    placing: 'Pedindo…', i_am_home: 'Cheguei',
    surge: 'Hora de pico', comfort_plus: 'Conforto+',
    searching_driver: 'Procurando motorista', in_ride: 'Em andamento',
    err_place_order: 'Erro ao pedir. Tente novamente.',
    err_calculate: 'Não foi possível calcular a rota.',
    err_cancel_order: 'Não foi possível cancelar.',
    close: 'Fechar', retry: 'Tentar novamente',
    err_load_data: 'Não foi possível carregar dados.',
    onboard_text: 'Inicie @TaxiBot e conclua o cadastro.',
    mode_driver: 'Modo: Motorista', mode_client: 'Modo: Passageiro',
    search_in_english_hint: '💡 Dica: pesquise endereços em inglês ou na escrita local.',
    geo_required_title: 'Localização necessária',
    geo_required_body: 'O acesso à localização é necessário para trabalhar como motorista. Permita nas configurações do navegador.',
    geo_retry_btn: 'Permiti — tentar novamente',
    geo_active: 'Localização ativa',
    geo_inactive: 'Localização indisponível',
  },
  uk: {
    where_to: 'Куди їдемо?', calculate_trip: 'Розрахувати поїздку',
    placing: 'Розміщуємо…', i_am_home: 'Я вже вдома',
    surge: 'Пік', comfort_plus: 'Комфорт+',
    searching_driver: 'Шукаємо водія', in_ride: 'У дорозі',
    err_place_order: 'Не вдалося розмістити замовлення. Спробуйте ще раз.',
    err_calculate: 'Не вдалося розрахувати маршрут.',
    err_cancel_order: 'Не вдалося скасувати замовлення.',
    close: 'Закрити', retry: 'Повторити',
    err_load_data: 'Не вдалося завантажити дані.',
    onboard_text: 'Запустіть @TaxiBot і пройдіть реєстрацію.',
    mode_driver: 'Режим: Водій', mode_client: 'Режим: Пасажир',
    map_hint_a: 'Натисніть — місце подачі', map_hint_b: 'Натисніть — місце призначення',
    search_in_english_hint: '💡 Порада: пошук адрес найкраще працює латиницею або кирилицею.',
    geo_required_title: 'Потрібна геолокація',
    geo_required_body: 'Для роботи водієм потрібно дозволити доступ до геолокації в налаштуваннях браузера.',
    geo_retry_btn: 'Я дозволив — спробувати знову',
    geo_active: 'Геолокація активна',
    geo_inactive: 'Геолокація недоступна',
  },
  tr: {
    where_to: 'Nereye?', calculate_trip: 'Rota hesapla',
    placing: 'Sipariş veriliyor…', i_am_home: 'Evdeyim',
    surge: 'Yoğun saat', comfort_plus: 'Konfor+',
    searching_driver: 'Sürücü aranıyor', in_ride: 'Yolda',
    err_place_order: 'Sipariş verilemedi. Tekrar deneyin.',
    err_calculate: 'Rota hesaplanamadı.',
    err_cancel_order: 'İptal edilemedi.',
    close: 'Kapat', retry: 'Tekrar dene',
    err_load_data: 'Veriler yüklenemedi.',
    onboard_text: "@TaxiBot'u başlatın ve kaydı tamamlayın.",
    mode_driver: 'Mod: Sürücü', mode_client: 'Mod: Yolcu',
    map_hint_a: 'Dokun — alış noktası', map_hint_b: 'Dokun — varış noktası',
    search_in_english_hint: '💡 İpucu: İngilizce veya yerel alfabeyle arama daha iyi sonuç verir.',
    geo_required_title: 'Konum gerekli',
    geo_required_body: 'Sürücü olarak çalışmak için konum erişimi gereklidir. Lütfen tarayıcı ayarlarından izin verin.',
    geo_retry_btn: 'İzin verdim — tekrar dene',
    geo_active: 'Konum aktif',
    geo_inactive: 'Konum kullanılamıyor',
  },
  zh: {
    where_to: '去哪里？', calculate_trip: '计算路线',
    placing: '正在下单…', i_am_home: '我到家了',
    surge: '高峰时段', comfort_plus: '舒适+',
    searching_driver: '正在寻找司机', in_ride: '行程中',
    err_place_order: '下单失败，请重试。',
    err_calculate: '路线计算失败。',
    err_cancel_order: '取消失败。',
    close: '关闭', retry: '重试',
    err_load_data: '数据加载失败。',
    onboard_text: '请先启动 @TaxiBot 并完成注册。',
    mode_driver: '模式：司机', mode_client: '模式：乘客',
    map_hint_a: '点击 — 出发点', map_hint_b: '点击 — 目的地',
    search_in_english_hint: '💡 提示：支持中英文搜索，英文效果更佳。',
    geo_required_title: '需要位置权限',
    geo_required_body: '作为司机工作需要位置访问权限。请在浏览器设置中允许。',
    geo_retry_btn: '我已允许 — 重试',
    geo_active: '位置已激活',
    geo_inactive: '位置不可用',
  },
  ar: {
    where_to: 'إلى أين؟', calculate_trip: 'احسب المسار',
    placing: 'جارٍ الطلب…', i_am_home: 'أنا في المنزل',
    surge: 'ذروة', comfort_plus: 'مريح+',
    searching_driver: 'جارٍ البحث عن سائق', in_ride: 'في الطريق',
    err_place_order: 'فشل في تقديم الطلب. حاول مرة أخرى.',
    err_calculate: 'تعذّر حساب المسار.',
    err_cancel_order: 'تعذّر الإلغاء.',
    close: 'إغلاق', retry: 'إعادة المحاولة',
    err_load_data: 'تعذّر تحميل البيانات.',
    onboard_text: 'ابدأ @TaxiBot وأكمل التسجيل.',
    mode_driver: 'وضع السائق', mode_client: 'وضع الراكب',
    map_hint_a: 'اضغط — نقطة الالتقاء', map_hint_b: 'اضغط — الوجهة',
    search_in_english_hint: '💡 نصيحة: يمكن البحث بالعربية والإنجليزية، الإنجليزية تعطي أفضل النتائج.',
    geo_required_title: 'الموقع مطلوب',
    geo_required_body: 'يلزم الوصول إلى الموقع للعمل كسائق. يرجى السماح به في إعدادات المتصفح.',
    geo_retry_btn: 'سمحت — حاول مجدداً',
    geo_active: 'الموقع نشط',
    geo_inactive: 'الموقع غير متاح',
  },
  fa: {
    where_to: 'کجا؟', calculate_trip: 'محاسبه مسیر',
    placing: 'در حال سفارش…', i_am_home: 'رسیدم خانه',
    surge: 'اوج ترافیک', comfort_plus: 'آسایش+',
    searching_driver: 'جستجوی راننده', in_ride: 'در مسیر',
    err_place_order: 'خطا در ثبت سفارش. دوباره امتحان کنید.',
    err_calculate: 'محاسبه مسیر ناموفق بود.',
    err_cancel_order: 'لغو ناموفق بود.',
    close: 'بستن', retry: 'تلاش مجدد',
    err_load_data: 'بارگیری داده ناموفق بود.',
    onboard_text: 'برای استفاده، @TaxiBot را راه‌اندازی کنید و ثبت‌نام را کامل کنید.',
    mode_driver: 'حالت راننده', mode_client: 'حالت مسافر',
    map_hint_a: 'لمس کنید — نقطه سوار شدن', map_hint_b: 'لمس کنید — مقصد',
    search_in_english_hint: '💡 نکته: جستجو به فارسی و انگلیسی کار می‌کند، انگلیسی نتایج بهتری دارد.',
    geo_required_title: 'موقعیت مکانی لازم است',
    geo_required_body: 'برای کار به عنوان راننده به دسترسی به موقعیت مکانی نیاز است. لطفاً در تنظیمات مرورگر اجازه دهید.',
    geo_retry_btn: 'اجازه دادم — دوباره امتحان کن',
    geo_active: 'موقعیت فعال است',
    geo_inactive: 'موقعیت در دسترس نیست',
  },
};
Object.keys(_EXTRA).forEach(code => {
  if (TEXTS[code]) Object.assign(TEXTS[code], _EXTRA[code]);
});

// ── Geolocation denial modal (detailed) ──────────────────────────────────────
const _GEO2 = {
  ru: {
    geo_required_title:  'Геолокация обязательна',
    geo_required_text:
      'Без доступа к геолокации вы не можете работать водителем в нашем сервисе.\n\n' +
      'Геолокация необходима для:\n' +
      '• Отображения вашей позиции клиентам\n' +
      '• Получения заказов рядом с вами\n' +
      '• Построения маршрута до пассажира\n\n' +
      'Пожалуйста, разрешите доступ к геолокации в настройках браузера и перезагрузите приложение.',
    geo_required_btn:    'Как разрешить геолокацию',
    geo_ios_hint:        'Настройки → Safari → Геолокация → Разрешить',
    geo_android_hint:    'Настройки браузера → Конфиденциальность → Настройки сайтов → Геолокация → Разрешить',
    geo_permission_title: 'Разрешите геолокацию',
    geo_permission_desc:  'Для работы водителем нужна геолокация — чтобы клиенты видели вас на карте и вы получали ближайшие заказы.',
    geo_permission_btn:   '📍 Разрешить геолокацию',
    geo_denied_text:      'Вы запретили доступ к геолокации.\n\nЧтобы продолжить, разрешите геолокацию в настройках браузера, затем нажмите «Попробовать снова».',
    geo_retry_btn:        '🔄 Попробовать снова',
    geo_show_instructions: '📋 Как разрешить',
    geo_denied_hint:      'Геолокация запрещена. Разрешите в настройках браузера.',
    geo_ios_telegram_steps:
      'Telegram → Настройки профиля → Конфиденциальность → Местоположение → Разрешить',
    geo_android_telegram_steps:
      'Настройки → Приложения → Telegram → Разрешения → Местоположение → Разрешить',
  },
  en: {
    geo_required_title:  'Location access required',
    geo_required_text:
      'Without location access you cannot work as a driver in our service.\n\n' +
      'Location is required for:\n' +
      '• Showing your position to clients\n' +
      '• Receiving nearby ride requests\n' +
      '• Building route to passenger\n\n' +
      'Please allow location access in your browser settings and reload the app.',
    geo_required_btn:    'How to enable location',
    geo_ios_hint:        'Settings → Safari → Location → Allow',
    geo_android_hint:    'Browser Settings → Privacy → Site Settings → Location → Allow',
    geo_permission_title: 'Allow location access',
    geo_permission_desc:  'Location is required to work as a driver — so clients can see you on the map and you receive nearby ride requests.',
    geo_permission_btn:   '📍 Allow location',
    geo_denied_text:      'You denied location access.\n\nTo continue, allow location in your browser settings, then tap "Try again".',
    geo_retry_btn:        '🔄 Try again',
    geo_show_instructions: '📋 How to enable',
    geo_denied_hint:      'Location denied. Please allow it in your browser settings.',
    geo_ios_telegram_steps:
      'Telegram → Profile Settings → Privacy → Location → Allow',
    geo_android_telegram_steps:
      'Settings → Apps → Telegram → Permissions → Location → Allow',
  },
  uk: {
    geo_required_title:  'Геолокація обов\'язкова',
    geo_required_text:
      'Без доступу до геолокації ви не можете працювати водієм у нашому сервісі.\n\n' +
      'Геолокація необхідна для:\n' +
      '• Відображення вашої позиції клієнтам\n' +
      '• Отримання замовлень поблизу вас\n' +
      '• Побудови маршруту до пасажира\n\n' +
      'Будь ласка, дозвольте доступ до геолокації в налаштуваннях браузера та перезавантажте застосунок.',
    geo_required_btn:    'Як дозволити геолокацію',
    geo_ios_hint:        'Налаштування → Safari → Геолокація → Дозволити',
    geo_android_hint:    'Налаштування браузера → Конфіденційність → Налаштування сайтів → Геолокація → Дозволити',
    geo_permission_title: 'Дозвольте геолокацію',
    geo_permission_desc:  'Для роботи водієм потрібна геолокація — щоб клієнти бачили вас на карті та ви отримували найближчі замовлення.',
    geo_permission_btn:   '📍 Дозволити геолокацію',
    geo_denied_text:      'Ви заборонили доступ до геолокації.\n\nЩоб продовжити, дозвольте геолокацію в налаштуваннях браузера, потім натисніть «Спробувати знову».',
    geo_retry_btn:        '🔄 Спробувати знову',
  },
  de: {
    geo_required_title:  'Standort erforderlich',
    geo_required_text:
      'Ohne Standortzugriff können Sie nicht als Fahrer in unserem Service arbeiten.\n\n' +
      'Standort wird benötigt für:\n' +
      '• Anzeige Ihrer Position für Kunden\n' +
      '• Empfang von Fahraufträgen in Ihrer Nähe\n' +
      '• Routenplanung zum Fahrgast\n\n' +
      'Bitte erlauben Sie den Standortzugriff in den Browsereinstellungen und laden Sie die App neu.',
    geo_required_btn:    'So aktivieren Sie den Standort',
    geo_ios_hint:        'Einstellungen → Safari → Standort → Erlauben',
    geo_android_hint:    'Browsereinstellungen → Datenschutz → Seiteneinstellungen → Standort → Erlauben',
    geo_permission_title: 'Standort freigeben',
    geo_permission_desc:  'Für die Arbeit als Fahrer wird der Standort benötigt — damit Kunden Sie auf der Karte sehen und Sie nahegelegene Aufträge erhalten.',
    geo_permission_btn:   '📍 Standort freigeben',
    geo_denied_text:      'Sie haben den Standortzugriff verweigert.\n\nUm fortzufahren, erlauben Sie den Standort in den Browsereinstellungen und tippen Sie auf „Erneut versuchen".',
    geo_retry_btn:        '🔄 Erneut versuchen',
  },
  fr: {
    geo_required_title:  'Localisation requise',
    geo_required_text:
      'Sans accès à la localisation, vous ne pouvez pas travailler comme chauffeur dans notre service.\n\n' +
      'La localisation est nécessaire pour :\n' +
      '• Afficher votre position aux clients\n' +
      '• Recevoir des demandes de course à proximité\n' +
      '• Calculer l\'itinéraire jusqu\'au passager\n\n' +
      'Veuillez autoriser l\'accès à la localisation dans les paramètres du navigateur et recharger l\'application.',
    geo_required_btn:    'Comment activer la localisation',
    geo_ios_hint:        'Réglages → Safari → Localisation → Autoriser',
    geo_android_hint:    'Paramètres navigateur → Confidentialité → Paramètres du site → Localisation → Autoriser',
    geo_permission_title: 'Autoriser la localisation',
    geo_permission_desc:  'La localisation est requise pour travailler comme chauffeur — afin que les clients vous voient sur la carte et que vous receviez les courses à proximité.',
    geo_permission_btn:   '📍 Autoriser la localisation',
    geo_denied_text:      'Vous avez refusé l\'accès à la localisation.\n\nPour continuer, autorisez la localisation dans les paramètres du navigateur, puis appuyez sur « Réessayer ».',
    geo_retry_btn:        '🔄 Réessayer',
  },
  es: {
    geo_required_title:  'Ubicación requerida',
    geo_required_text:
      'Sin acceso a la ubicación no puedes trabajar como conductor en nuestro servicio.\n\n' +
      'La ubicación es necesaria para:\n' +
      '• Mostrar tu posición a los clientes\n' +
      '• Recibir solicitudes de viaje cercanas\n' +
      '• Trazar la ruta hasta el pasajero\n\n' +
      'Por favor, permite el acceso a la ubicación en los ajustes del navegador y recarga la aplicación.',
    geo_required_btn:    'Cómo habilitar la ubicación',
    geo_ios_hint:        'Ajustes → Safari → Ubicación → Permitir',
    geo_android_hint:    'Ajustes del navegador → Privacidad → Configuración del sitio → Ubicación → Permitir',
    geo_permission_title: 'Permitir ubicación',
    geo_permission_desc:  'La ubicación es necesaria para trabajar como conductor — para que los clientes te vean en el mapa y recibas solicitudes cercanas.',
    geo_permission_btn:   '📍 Permitir ubicación',
    geo_denied_text:      'Has denegado el acceso a la ubicación.\n\nPara continuar, permite la ubicación en los ajustes del navegador y pulsa «Intentar de nuevo».',
    geo_retry_btn:        '🔄 Intentar de nuevo',
  },
  it: {
    geo_required_title:  'Posizione richiesta',
    geo_required_text:
      'Senza accesso alla posizione non puoi lavorare come autista nel nostro servizio.\n\n' +
      'La posizione è necessaria per:\n' +
      '• Mostrare la tua posizione ai clienti\n' +
      '• Ricevere richieste di corse vicine\n' +
      '• Costruire il percorso fino al passeggero\n\n' +
      'Consenti l\'accesso alla posizione nelle impostazioni del browser e ricarica l\'app.',
    geo_required_btn:    'Come abilitare la posizione',
    geo_ios_hint:        'Impostazioni → Safari → Posizione → Consenti',
    geo_android_hint:    'Impostazioni browser → Privacy → Impostazioni sito → Posizione → Consenti',
    geo_permission_title: 'Consenti la posizione',
    geo_permission_desc:  'La posizione è necessaria per lavorare come autista — affinché i clienti ti vedano sulla mappa e tu riceva le corse vicine.',
    geo_permission_btn:   '📍 Consenti la posizione',
    geo_denied_text:      'Hai negato l\'accesso alla posizione.\n\nPer continuare, consenti la posizione nelle impostazioni del browser e premi «Riprova».',
    geo_retry_btn:        '🔄 Riprova',
  },
  pt: {
    geo_required_title:  'Localização necessária',
    geo_required_text:
      'Sem acesso à localização você não pode trabalhar como motorista no nosso serviço.\n\n' +
      'A localização é necessária para:\n' +
      '• Mostrar sua posição aos clientes\n' +
      '• Receber solicitações de corrida próximas\n' +
      '• Criar rota até o passageiro\n\n' +
      'Permita o acesso à localização nas configurações do navegador e recarregue o aplicativo.',
    geo_required_btn:    'Como ativar a localização',
    geo_ios_hint:        'Configurações → Safari → Localização → Permitir',
    geo_android_hint:    'Configurações do navegador → Privacidade → Configurações do site → Localização → Permitir',
    geo_permission_title: 'Permitir localização',
    geo_permission_desc:  'A localização é necessária para trabalhar como motorista — para que os clientes te vejam no mapa e você receba corridas próximas.',
    geo_permission_btn:   '📍 Permitir localização',
    geo_denied_text:      'Você negou o acesso à localização.\n\nPara continuar, permita a localização nas configurações do navegador e toque em «Tentar novamente».',
    geo_retry_btn:        '🔄 Tentar novamente',
  },
  tr: {
    geo_required_title:  'Konum erişimi gerekli',
    geo_required_text:
      'Konum erişimi olmadan hizmetimizde sürücü olarak çalışamazsınız.\n\n' +
      'Konum şunlar için gereklidir:\n' +
      '• Konumunuzu müşterilere göstermek\n' +
      '• Yakındaki yolculuk taleplerini almak\n' +
      '• Yolcuya rota oluşturmak\n\n' +
      'Lütfen tarayıcı ayarlarından konum erişimine izin verin ve uygulamayı yeniden yükleyin.',
    geo_required_btn:    'Konumu nasıl etkinleştirirsiniz',
    geo_ios_hint:        'Ayarlar → Safari → Konum → İzin Ver',
    geo_android_hint:    'Tarayıcı Ayarları → Gizlilik → Site Ayarları → Konum → İzin Ver',
    geo_permission_title: 'Konuma izin verin',
    geo_permission_desc:  'Sürücü olarak çalışmak için konum gereklidir — müşterilerin sizi haritada görmesi ve yakın yolculuk talepleri alabilmeniz için.',
    geo_permission_btn:   '📍 Konuma izin ver',
    geo_denied_text:      'Konum erişimini reddettiniz.\n\nDevam etmek için tarayıcı ayarlarından konuma izin verin ve «Tekrar dene» butonuna basın.',
    geo_retry_btn:        '🔄 Tekrar dene',
  },
  zh: {
    geo_required_title:  '需要位置权限',
    geo_required_text:
      '没有位置访问权限，您无法在我们的服务中担任司机。\n\n' +
      '位置权限用于：\n' +
      '• 向乘客显示您的位置\n' +
      '• 接收附近的乘车请求\n' +
      '• 规划前往乘客的路线\n\n' +
      '请在浏览器设置中允许位置访问，然后重新加载应用。',
    geo_required_btn:    '如何开启位置权限',
    geo_ios_hint:        '设置 → Safari → 位置 → 允许',
    geo_android_hint:    '浏览器设置 → 隐私 → 网站设置 → 位置 → 允许',
    geo_permission_title: '允许位置权限',
    geo_permission_desc:  '担任司机需要位置权限——让乘客在地图上看到您，并接收附近的乘车请求。',
    geo_permission_btn:   '📍 允许位置',
    geo_denied_text:      '您拒绝了位置访问权限。\n\n如需继续，请在浏览器设置中允许位置权限，然后点击「重试」。',
    geo_retry_btn:        '🔄 重试',
  },
  ar: {
    geo_required_title:  'الموقع مطلوب',
    geo_required_text:
      'بدون الوصول إلى الموقع، لا يمكنك العمل كسائق في خدمتنا.\n\n' +
      'الموقع ضروري من أجل:\n' +
      '• عرض موقعك للعملاء\n' +
      '• استقبال طلبات التوصيل القريبة\n' +
      '• بناء مسار حتى الراكب\n\n' +
      'يرجى السماح بالوصول إلى الموقع في إعدادات المتصفح وإعادة تحميل التطبيق.',
    geo_required_btn:    'كيفية تفعيل الموقع',
    geo_ios_hint:        'الإعدادات → Safari → الموقع → السماح',
    geo_android_hint:    'إعدادات المتصفح → الخصوصية → إعدادات الموقع → الموقع → السماح',
    geo_permission_title: 'السماح بالموقع',
    geo_permission_desc:  'الموقع ضروري للعمل كسائق — حتى يراك العملاء على الخريطة وتستقبل الطلبات القريبة.',
    geo_permission_btn:   '📍 السماح بالموقع',
    geo_denied_text:      'لقد رفضت الوصول إلى الموقع.\n\nللمتابعة، اسمح بالموقع في إعدادات المتصفح ثم اضغط «إعادة المحاولة».',
    geo_retry_btn:        '🔄 إعادة المحاولة',
  },
  fa: {
    geo_required_title:  'موقعیت مکانی لازم است',
    geo_required_text:
      'بدون دسترسی به موقعیت مکانی نمی‌توانید به عنوان راننده در سرویس ما کار کنید.\n\n' +
      'موقعیت مکانی برای موارد زیر لازم است:\n' +
      '• نمایش موقعیت شما به مشتریان\n' +
      '• دریافت درخواست‌های سفر نزدیک\n' +
      '• ساخت مسیر تا مسافر\n\n' +
      'لطفاً در تنظیمات مرورگر به موقعیت مکانی دسترسی دهید و برنامه را مجدداً بارگذاری کنید.',
    geo_required_btn:    'چگونه موقعیت مکانی را فعال کنیم',
    geo_ios_hint:        'تنظیمات → Safari → موقعیت مکانی → اجازه دادن',
    geo_android_hint:    'تنظیمات مرورگر → حریم خصوصی → تنظیمات سایت → موقعیت مکانی → اجازه دادن',
    geo_permission_title: 'اجازه دسترسی به موقعیت',
    geo_permission_desc:  'برای کار به عنوان راننده موقعیت مکانی لازم است — تا مشتریان شما را روی نقشه ببینند و درخواست‌های نزدیک دریافت کنید.',
    geo_permission_btn:   '📍 اجازه دسترسی به موقعیت',
    geo_denied_text:      'شما دسترسی به موقعیت مکانی را رد کردید.\n\nبرای ادامه، در تنظیمات مرورگر دسترسی را بدهید و «تلاش مجدد» را بزنید.',
    geo_retry_btn:        '🔄 تلاش مجدد',
  },
};
Object.keys(_GEO2).forEach(code => {
  if (!TEXTS[code]) TEXTS[code] = {};
  Object.assign(TEXTS[code], _GEO2[code]);
});

// ── Driver verification ───────────────────────────────────────────────────────
const _VERIFY = {
  ru: {
    pending_verification: '⏳ Заявка на рассмотрении\n\nТвои данные переданы в поддержку. После проверки ты сможешь выходить на линию.',
    driver_not_verified:  '⛔ Учётная запись ещё не верифицирована.\n\nДождись подтверждения от поддержки.',
  },
  en: {
    pending_verification: '⏳ Application under review\n\nYour details have been forwarded to support. Once verified, you\'ll be able to go online.',
    driver_not_verified:  '⛔ Your account is not yet verified.\n\nWait for confirmation from support.',
  },
  uk: {
    pending_verification: '⏳ Заявку на розгляді\n\nДані передані до підтримки. Після перевірки ти зможеш виходити на лінію.',
    driver_not_verified:  '⛔ Обліковий запис ще не верифіковано.\n\nЗачекай підтвердження від підтримки.',
  },
  de: {
    pending_verification: '⏳ Antrag in Bearbeitung\n\nIhre Daten wurden an den Support weitergeleitet. Nach der Verifizierung können Sie online gehen.',
    driver_not_verified:  '⛔ Ihr Konto ist noch nicht verifiziert.\n\nWarten Sie auf die Bestätigung vom Support.',
  },
  fr: {
    pending_verification: '⏳ Demande en cours d\'examen\n\nVos données ont été transmises au support. Une fois vérifié, vous pourrez vous connecter.',
    driver_not_verified:  '⛔ Votre compte n\'est pas encore vérifié.\n\nAttendez la confirmation du support.',
  },
  es: {
    pending_verification: '⏳ Solicitud en revisión\n\nTus datos han sido enviados al soporte. Una vez verificado, podrás conectarte.',
    driver_not_verified:  '⛔ Tu cuenta aún no está verificada.\n\nEspera la confirmación del soporte.',
  },
  it: {
    pending_verification: '⏳ Richiesta in elaborazione\n\nI tuoi dati sono stati inoltrati al supporto. Una volta verificato, potrai andare online.',
    driver_not_verified:  '⛔ Il tuo account non è ancora verificato.\n\nAttendi la conferma del supporto.',
  },
  pt: {
    pending_verification: '⏳ Solicitação em análise\n\nSeus dados foram encaminhados ao suporte. Após a verificação, você poderá ir online.',
    driver_not_verified:  '⛔ Sua conta ainda não foi verificada.\n\nAguarde a confirmação do suporte.',
  },
  tr: {
    pending_verification: '⏳ Başvuru inceleniyor\n\nBilgileriniz destek ekibine iletildi. Doğrulandıktan sonra çevrimiçi olabilirsiniz.',
    driver_not_verified:  '⛔ Hesabınız henüz doğrulanmadı.\n\nDestek ekibinin onayını bekleyin.',
  },
  zh: {
    pending_verification: '⏳ 申请审核中\n\n您的信息已发送给客服。审核通过后即可上线。',
    driver_not_verified:  '⛔ 您的账号尚未验证。\n\n请等待客服确认。',
  },
  ar: {
    pending_verification: '⏳ الطلب قيد المراجعة\n\nتم إرسال بياناتك إلى الدعم. بعد التحقق ستتمكن من الاتصال.',
    driver_not_verified:  '⛔ حسابك لم يتم التحقق منه بعد.\n\nانتظر تأكيداً من الدعم.',
  },
  fa: {
    pending_verification: '⏳ درخواست در حال بررسی\n\nاطلاعات شما به پشتیبانی ارسال شد. پس از تأیید می‌توانید آنلاین شوید.',
    driver_not_verified:  '⛔ حساب شما هنوز تأیید نشده است.\n\nمنتظر تأیید پشتیبانی باشید.',
  },
};
Object.keys(_VERIFY).forEach(code => {
  if (!TEXTS[code]) TEXTS[code] = {};
  Object.assign(TEXTS[code], _VERIFY[code]);
});

// ── For languages not yet in the full list, fall back to English ──────────────
// (nl, pl, be, kk, uz, ka, hy, ro, sv, az, ja, ko, hi, id, th, vi, tl, ha)
// These all get English strings — bot already has native strings for these via i18n.py
['nl','pl','be','kk','uz','ka','hy','ro','sv','az','ja','ko','hi','id','th','vi','tl','ha'].forEach(
  (code) => { if (!TEXTS[code]) TEXTS[code] = TEXTS['en']; }
);

/**
 * Return the translated string for *key* in *lang*.
 * Falls back to English, then to the key itself.
 * @param {string} key
 * @param {string} [lang='en']
 * @returns {string}
 */
export function t(key, lang = 'en') {
  const langTexts = TEXTS[lang] ?? TEXTS['en'] ?? {};
  return langTexts[key] ?? (TEXTS['en'] ?? {})[key] ?? key;
}

export default { t, formatPrice, LANGUAGES, RTL_LANGS };
