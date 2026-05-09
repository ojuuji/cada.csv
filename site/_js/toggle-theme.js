(() => {
  const html = document.documentElement;
  const themes = {
    light: { icon: 'bi-sun-fill',    next: 'dark',  label: 'Light mode' },
    dark:  { icon: 'bi-moon-fill',   next: 'auto',  label: 'Dark mode'  },
    auto:  { icon: 'bi-circle-half', next: 'light', label: 'Auto mode' },
  };
  const systemTheme = () => window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  const currentTheme = () => localStorage.getItem('theme') ?? 'auto';

  const apply = (theme) => {
    html.setAttribute('data-bs-theme', theme === 'auto' ? systemTheme() : theme);

    document.querySelectorAll('.theme-icon').forEach(icon => {
      icon.className = `bi ${themes[theme].icon} theme-icon`;
    });
    document.querySelectorAll('.theme-label').forEach(label => {
      label.textContent = themes[theme].label;
    });
  };

  apply(currentTheme());

  document.querySelectorAll('.theme-toggle').forEach(btn => {
    btn.addEventListener('click', () => {
      const next = themes[currentTheme()].next;
      localStorage.setItem('theme', next);
      apply(next);
    });
  });

  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
    if (currentTheme() === 'auto') apply('auto');
  });
})();
