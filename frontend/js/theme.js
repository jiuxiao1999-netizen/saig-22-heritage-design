// Run before style resolution so the stored theme appears on first paint.
try {
  if (localStorage.getItem('moyi.theme') === 'dark') document.documentElement.dataset.theme = 'dark'
} catch { /* Private browsing may disable storage. */ }
