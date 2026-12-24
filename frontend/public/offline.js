document.addEventListener('DOMContentLoaded', () => {
  const retryButton = document.getElementById('retry-connection-btn');
  if (retryButton) {
    retryButton.addEventListener('click', () => {
      window.location.reload();
    });
  }
});

window.addEventListener('online', () => {
  window.location.reload();
});
