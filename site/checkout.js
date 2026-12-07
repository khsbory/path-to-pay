'use strict';
document.getElementById('pay').addEventListener('click', () => {
  document.getElementById('confirmation').textContent = 'Demo order complete. No payment was made.';
});
for (const button of document.querySelectorAll('button[aria-controls]')) {
  button.addEventListener('click', () => {
    const panel = document.getElementById(button.getAttribute('aria-controls'));
    panel.hidden = !panel.hidden;
    button.setAttribute('aria-expanded', String(!panel.hidden));
  });
}
