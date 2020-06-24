<!doctype html>
<html lang="en">
  <head>
    <!-- Required meta tags -->
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta http-equiv="X-UA=Compatible" content="ie=edge">
    <link rel="stylesheet" href="/l/bs-lib/css/bootstrap.css">
    <link rel="stylesheet" href="index.css">
    <script src=/l/bs-lib/js/bootstrap.css></script>
    <title>implemetning Google News</title>
  </head>
  <body>
    <?php
    #$url = "https://newsapi.org/v2/everything?q=Reliance+Industries&apiKey=0afae0885b534615b93942744eddcf89";
    $s = "blockchain+UAE";
    $url = "https://newsapi.org/v2/everything?q=" . $s . "&apiKey=0afae0885b534615b93942744eddcf89";
    $response = file_get_contents($url);
    $news_data=json_decode($response)
    ?>
    <div class="jumbotron">
    <h1> Google News API | PHP Example</h1>
    </div>
    <div class="container-fluid">
    <?php
    foreach($news_data->articles as $news)
    {
    ?>
    <div class="row NewsGrid">
        <div class="col-md-3">
          <img src="<?php echo $news->urlToImage ?>" alt="News thumbnail" class="rounded">
        </div>
        <div class="col-md-9">
          <h4><?php echo $news->title ?></h4>
          <h6><?php echo $news->description ?></h6>
          <p> 
          
          <a href=<?php echo $news->url ?> target="_blank">Full News </a>
          </p>
          <h6>Aurther: <?php echo $news->author ?></h6>
          <h6>Published <?php echo $news->publishedAt ?></h6>
          <h6>Source <?php echo $news->source->name ?></h6>
          
        </div>
      </div>
  <?php
    }
    ?>
    </div>
  </body>
</html>