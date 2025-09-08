// news-pwa/static/app.js
const list = document.getElementById('list');
const updatedAtEl = document.getElementById('updatedAt');
const refreshBtn = document.getElementById('refreshBtn');
const installBtn = document.getElementById('installBtn');
const iosA2HS = document.getElementById('iosA2HS');
const dismissA2HS = document.getElementById('dismissA2HS');

let deferredPrompt = null;

// ------------ Fetch & render feed ------------
async function load() {
  try {
    const res = await fetch('api.php', { cache: 'no-store' });
    const data = await res.json();
    updatedAtEl.textContent = new Date(data.updatedAt).toLocaleString();
    list.innerHTML = data.items.map(item => `
      <article class="card">
        <a href="${item.link}" target="_blank" rel="noopener">
          <h2>${item.title}</h2>
          <p class="meta">${new Date(item.date).toLocaleString()} • ${item.source}</p>
        </a>
      </article>
    `).join('');
    list.setAttribute('aria-busy', 'false');
  } catch (e) {
    list.innerHTML = `<p class="error">Couldn’t load news. You can still view cached stories offline.</p>`;
    list.setAttribute('aria-busy', 'false');
  }
}
load();

// ------------ SW update → show Refresh ------------
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.ready.then(reg => {
    reg.addEventListener('updatefound', () => {
      const sw = reg.installing;
      sw?.addEventListener('statechange', () => {
        if (sw.state === 'installed' && navigator.serviceWorker.controller) {
          refreshBtn.hidden = false;
        }
      });
    });
  });

  refreshBtn.addEventListener('click', async () => {
    const reg = await navigator.serviceWorker.getRegistration();
    reg?.waiting?.postMessage({ type: 'SKIP_WAITING' });
  });

  navigator.serviceWorker.addEventListener('controllerchange', () => {
    // New SW took control → reload to get the fresh app
    location.reload();
  });
}

// ------------ Install flow (Chrome/Edge/Android/Desktop) ------------
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();               // stop the mini-infobar
  deferredPrompt = e;               // stash the event for our button
  if (!isStandalone()) {
    installBtn.hidden = false;      // show "Install" button
  }
});

installBtn?.addEventListener('click', async () => {
  if (!deferredPrompt) return;
  installBtn.disabled = true;
  deferredPrompt.prompt();
  const choice = await deferredPrompt.userChoice;
  // choice.outcome is 'accepted' or 'dismissed'
  deferredPrompt = null;
  installBtn.hidden = true;
});

// Hide install button if already installed
window.addEventListener('appinstalled', () => {
  installBtn.hidden = true;
});

// ------------ iOS Add to Home Screen guidance ------------
const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
function isStandalone() {
  // iOS Safari uses navigator.standalone, others use display-mode
  return (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches)
         || (navigator.standalone === true);
}

// Show hint only on iOS Safari, not in standalone, and remember dismissal
const A2HS_KEY = 'a2hs-dismissed';
if (isIOS && !isStandalone() && !localStorage.getItem(A2HS_KEY)) {
  // small delay so it doesn't pop instantly
  setTimeout(() => { iosA2HS.hidden = false; }, 800);
}
dismissA2HS?.addEventListener('click', () => {
  iosA2HS.hidden = true;
  localStorage.setItem(A2HS_KEY, '1');
});

// Also hide both prompts if already installed
if (isStandalone()) {
  installBtn.hidden = true;
  iosA2HS.hidden = true;
}
