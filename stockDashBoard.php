<html lang="en">
  <head>
    <meta charset="utf-8">
	<meta http-equiv="Cache-Control" content="no-cache" />
    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Raxy James">
    <meta name="generator" content="Raxy James">
    <title>Stock Watchlist Management</title>

    <!-- Bootstrap core CSS -->
	<link rel="stylesheet" href="/p/bs-lib/css/bootstrap.min.css" >
    </style>
    <!-- Custom styles for this template -->
    <style>
	  table {
		 font-family: verdana 10px;
	}
	</style>
  </head>
  <body>

<?php  
	require 'common.php'; 
	ConnectToDB();
	$pg_conn=$GLOBALS['conn'];
	require 'com-stock.php'; 
?>

   
<!-- Opening Database Connection -->

<!--  -->
<main role="main">
  <div class="container-fluid bg-success" style="color: Yellow;">
    <h4>Stock Portfolio Management</h4>
    <h6 style="color:white">
    <?php 
	  	echo "Today is " . date("l"). ", ". date("Y-m-d h:m") ;
     ?>
  </div>
  <br>

  </h6>
  <!-- Main jumbotron for a primary marketing message or call to action -->
    

  <div class="container-fluid">
  <div class="container-fluid bg-warning" style=""><h6>Portfolio - Open Position</h6></div>
	<?php ShowPortfolio("O"); ?>
	<div class="container-fluid bg-warning" style=""><h6>Portfolio - Closed Position</h6></div>
	<?php ShowPortfolio("C"); ?>
  
	<!--<div class="container-fluid bg-warning" style=""><h6>Google News</h6></div>-->
	<?php //ShowPortfolioNews(); ?>
  
	
	 <!-- show the closed Position -->
    <hr>
  </div> <!-- /container -->

</main>


<!-- Opening Database Connection -->
<?php
	$conn->close();
?>
<!--  -->

<footer class="container-fluid">
  <p>&copy; rcPro.in 2017-2020</p>
</footer>

<script src="https://code.jquery.com/jquery-3.5.1.slim.min.js" integrity="sha384-DfXdz2htPH0lsSSs5nCTpuj/zy4C+OGpamoFVy38MVBnE+IbbVYUew+OrCXaRkfj" crossorigin="anonymous"></script>
      <script>window.jQuery || document.write('<script src="/docs/4.5/assets/js/vendor/jquery.slim.min.js"><\/script>')</script><script src="/docs/4.5/dist/js/bootstrap.bundle.min.js" integrity="sha384-1CmrxMRARb6aLqgBO7yyAxTOQE2AKb9GfXnEo760AUcUmFx3ibVJJAzGytlQcNXd" crossorigin="anonymous"></script></body>
</html>

