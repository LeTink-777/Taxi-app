const tg = () => window.Telegram?.WebApp;

export const haptic = {
  light:   () => tg()?.HapticFeedback?.impactOccurred('light'),
  medium:  () => tg()?.HapticFeedback?.impactOccurred('medium'),
  heavy:   () => tg()?.HapticFeedback?.impactOccurred('heavy'),
  success: () => tg()?.HapticFeedback?.notificationOccurred('success'),
  warning: () => tg()?.HapticFeedback?.notificationOccurred('warning'),
  error:   () => tg()?.HapticFeedback?.notificationOccurred('error'),
  select:  () => tg()?.HapticFeedback?.selectionChanged(),
};
