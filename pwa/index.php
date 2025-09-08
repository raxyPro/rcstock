<?php /* news-pwa/index.php */ ?>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Tech News (PWA)</title>
  <meta name="theme-color" content="#0f172a" />
  <link rel="manifest" href="manifest.webmanifest">
  <link rel="stylesheet" href="static/styles.css">
</head>
<body>
  <header>
    <h1>Tech News</h1>
    <div class="header-actions">
      <button id="installBtn" hidden>Install App</button>
      <button id="refreshBtn" hidden>Refresh</button>
    </div>
  </header>

  <!-- iOS Add to Home Screen hint -->
  <div id="iosA2HS" class="a2hs" hidden>
    <div class="a2hs-content">
      <strong>Add to Home Screen</strong><br/>
      On iPhone/iPad: tap <span class="ios-share">Share</span> → <b>Add to Home Screen</b>
      <button id="dismissA2HS" aria-label="Dismiss">✕</button>
    </div>
  </div>

  <main id="list" role="feed" aria-busy="true"></main>

  <footer>
    <small>Updated <span id="updatedAt">…</span></small>
  </footer>

  <script>
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('service-worker.js');
    }
  </script>
  <script src="static/app.js" defer></script>
</body>
</html>
