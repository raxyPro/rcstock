<?php
// news-pwa/api.php
header('Content-Type: application/json; charset=utf-8');

$CACHE_FILE = __DIR__ . '/cache/feed.json';
$CACHE_TTL  = 600; // 10 minutes

$feeds = [
  'https://www.theverge.com/rss/index.xml',
  'https://techcrunch.com/feed/',
  'https://www.engadget.com/rss.xml',
  'https://arstechnica.com/feed/'
];

if (file_exists($CACHE_FILE) && (time() - filemtime($CACHE_FILE) < $CACHE_TTL)) {
  readfile($CACHE_FILE);
  exit;
}

function fetch_feed($url) {
  $ch = curl_init($url);
  curl_setopt_array($ch, [
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_FOLLOWLOCATION => true,
    CURLOPT_CONNECTTIMEOUT => 6,
    CURLOPT_TIMEOUT => 12,
    CURLOPT_USERAGENT => 'NewsPWA/1.0 (+https://example.com)',
    CURLOPT_ENCODING => ''
  ]);
  $xml = curl_exec($ch);
  curl_close($ch);
  if ($xml === false) return [];
  libxml_use_internal_errors(true);
  $feed = simplexml_load_string($xml);
  if (!$feed) return [];

  $items = [];
  if (isset($feed->channel->item)) {
    foreach ($feed->channel->item as $it) {
      $items[] = [
        'title' => (string)$it->title,
        'link'  => (string)$it->link,
        'date'  => strtotime((string)$it->pubDate ?: (string)$it->children('dc', true)->date),
        'source'=> parse_url($url, PHP_URL_HOST)
      ];
    }
  } elseif (isset($feed->entry)) {
    foreach ($feed->entry as $it) {
      $href = '';
      foreach ($it->link as $ln) {
        $attrs = $ln->attributes();
        if (!$href && isset($attrs['href'])) $href = (string)$attrs['href'];
      }
      $items[] = [
        'title' => (string)$it->title,
        'link'  => $href,
        'date'  => strtotime((string)$it->updated ?: (string)$it->published),
        'source'=> parse_url($url, PHP_URL_HOST)
      ];
    }
  }
  return $items;
}

$all = [];
foreach ($feeds as $f) $all = array_merge($all, fetch_feed($f));

$tmp = []; $out = [];
foreach ($all as $a) {
  if (!$a['link']) continue;
  $k = md5($a['link']);
  if (!isset($tmp[$k])) { $tmp[$k] = true; $out[] = $a; }
}
usort($out, fn($a,$b) => ($b['date'] ?? 0) <=> ($a['date'] ?? 0));
$out = array_slice($out, 0, 50);

$payload = [
  'updatedAt' => gmdate('c'),
  'items' => array_map(function($i) {
    return [
      'title'  => $i['title'],
      'link'   => $i['link'],
      'source' => $i['source'],
      'date'   => date('c', $i['date'] ?? time())
    ];
  }, $out)
];

@mkdir(dirname($CACHE_FILE), 0775, true);
$tmpFile = $CACHE_FILE . '.tmp';
file_put_contents($tmpFile, json_encode($payload, JSON_UNESCAPED_SLASHES|JSON_UNESCAPED_UNICODE));
rename($tmpFile, $CACHE_FILE);

echo json_encode($payload, JSON_UNESCAPED_SLASHES|JSON_UNESCAPED_UNICODE);
