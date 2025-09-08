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

  <div class="w3-bar w3-margin">
    <button class="w3-button w3-blue" onclick="loadNews('indian_business')">Indian Business</button>
    <button class="w3-button w3-green" onclick="loadNews('global_tech')">Global Tech</button>
    <button class="w3-button w3-orange" onclick="loadNews('indian_sports')">Indian Sports</button>
  </div>
  <main id="list" role="feed" aria-busy="true"></main>
  <div id="news-list"></div>

  <footer>
    <small>Updated <span id="updatedAt">…</span></small>
  </footer>

  <script>
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('service-worker.js');
    }
    function loadNews(category) {
      document.getElementById('news-list').innerHTML = 'Loading...';
      fetch('api.php?category=' + category)
        .then(r => r.json())
        .then(data => {
          let html = '<ul class="w3-ul">';
          data.articles.forEach(article => {
            html += `<li class="w3-padding-16">
                       <h3 class="w3-margin-bottom">${article.title}</h3>
                       <p class="w3-opacity">${new Date(article.publishedAt).toLocaleString()}</p>
                       <p>${article.description}</p>
                       <a href="${article.url}" class="w3-button w3-blue" target="_blank">Read more</a>
                     </li>`;
          });
          html += '</ul>';
          document.getElementById('news-list').innerHTML = html;
        })
        .catch(err => {
          document.getElementById('news-list').innerHTML = 'Failed to load news.';
          console.error(err);
        });
    }
  </script>
  <script src="static/app.js" defer></script>
</body>
</html>
