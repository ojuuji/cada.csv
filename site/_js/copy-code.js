(() => {
  document.querySelectorAll('.highlighter-rouge').forEach(block => {
    const code = block.querySelector('pre code');
    if (!code) return;

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn btn-sm btn-outline-secondary copy-btn';
    btn.setAttribute('aria-label', 'Copy code');
    btn.innerHTML = '<i class="bi bi-clipboard"></i>';

    btn.addEventListener('click', async () => {
      await navigator.clipboard.writeText(code.textContent);
      btn.innerHTML = '<i class="bi bi-check2"></i>';
      setTimeout(() => (btn.innerHTML = '<i class="bi bi-clipboard"></i>'), 1000);
    });

    block.appendChild(btn);
  });
})();
