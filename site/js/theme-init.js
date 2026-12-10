// Se carga en <head>, antes de pintar, para aplicar el tema guardado sin parpadeo.
try {
  const theme = localStorage.getItem('agenda-bilbao:theme');
  if (theme === 'light' || theme === 'dark') document.documentElement.dataset.theme = theme;
} catch { /* sin localStorage: se sigue el sistema */ }
