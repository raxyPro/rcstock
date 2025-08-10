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
	  table {font-family: "verdana",sans-serif;font-size: 14px;}
    h1 {background-color: #004e79;color: white;font-family: "AcuminPro-Regular",sans-serif;font-size: 24px;}
    h2 {background-color: #A6A1A0;color: white;font-family: "AcuminPro-Regular",sans-serif;font-size: 18px;}
    .tbl_news{
      width: 80%;
    }
	</style>

<script>
  function shownews(stk)
  {
    //alert("i am going to addrow");
    //alert(pos++)
    d=document.getElementById("div_news");
    d.innerHTML="<h2> News for " + stk + " </h>";
    h = "stockDashBoard.php?newscode="+stk;
    window.location.href=h;
    //alert(h);

  }
  </script>
    
  </head>
  <body>

<?php  
  require '../php-lib/common.php'; 
  require '../php-lib/db-lib.php'; 
	ConnectToDB();
	$pg_conn=$GLOBALS['conn'];
	require '../php-lib/com-stock.php'; 
?>

   
<!-- Opening Database Connection -->

<!--  -->

  <div class="container-fluid">
    <span>
    <h1>Stock Portfolio Management</h1>
    </span>


    <?php 
	  	echo "Today is " . date("l"). ", ". date("Y-m-d h:m") ;
     ?>
  
  <!-- Main jumbotron for a primary marketing message or call to action -->

  
  <h2> Consolidated Portfolio - Open </h2>
  <table id="pfopen" class= "table table-bordered table-sm">
	<?php ShowPortfolio("Nilesh","InvPF","O"); ?>
  </table>
  
  <h2> Consolidated Portfolio - Closed </h2>
  <table id="pfopen" class= "table table-bordered table-sm">
	<?php ShowPortfolio("Nilesh","InvPF","C"); ?>
  </table>

  <h2> Open Position</h2>
  <table id="pfopen" class= "table table-bordered table-sm">
	<?php ShowPortfolio("Nilesh","InvPos","O"); ?>
  </table>
  
  <div id=div_news>
  <?php
       $n = isset($_GET['newscode']) ? (string)$_GET['newscode'] : 'nostock';
       if ($n<>'nostock')
       {
          $n=$_GET["newscode"];
          echo sprintf("<h2> News - %s </h2>",$n);
          echo "<table class= 'table tbl_news table-bordered table-sm'>";
          showPortfolioNewsAPI("STOCK:".$n);
          echo "</table>";
       }
  ?>
  </div>

	<h2> Closed Position</h2>
  <table class= "table table-bordered table-sm">
	<?php ShowPortfolio("Nilesh","InvPos","C"); ?>
  </table>
	<!--<div class="container-fluid bg-warning" style=""><h6>Google News</h6></div>-->
  <?php //ShowPortfolioNews(); ?>
  <!-- show the closed Position -->
  </div> <!-- /container -->




<!-- Opening Database Connection -->
<?php
	$conn->close();
?>
<!--  -->

<footer class="container-fluid">
  <p>&copy; rcPro.in 2017-2020</p>
</footer>
</div>
<script src="https://code.jquery.com/jquery-3.5.1.slim.min.js" integrity="sha384-DfXdz2htPH0lsSSs5nCTpuj/zy4C+OGpamoFVy38MVBnE+IbbVYUew+OrCXaRkfj" crossorigin="anonymous"></script>
      <script>window.jQuery || document.write('<script src="/docs/4.5/assets/js/vendor/jquery.slim.min.js"><\/script>')</script><script src="/docs/4.5/dist/js/bootstrap.bundle.min.js" integrity="sha384-1CmrxMRARb6aLqgBO7yyAxTOQE2AKb9GfXnEo760AUcUmFx3ibVJJAzGytlQcNXd" crossorigin="anonymous"></script></body>
</html>

