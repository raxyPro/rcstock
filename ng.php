<html lang="en">
  <head>
    <meta charset="utf-8">
	<meta http-equiv="Cache-Control" content="no-cache" />
    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Raxy James">
    <meta name="generator" content="Raxy James">
    <title>Stock Watchlist Management</title>

    <link rel="canonical" href="https://getbootstrap.com/docs/4.5/examples/jumbotron/">

    <!-- Bootstrap core CSS -->
	
	<link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.0/css/bootstrap.min.css" integrity="sha384-9aIt2nRpC12Uk9gS9baDl411NQApFmC26EwAOH8WgZl5MYYxFfc+NcPb1dKGj7Sk" crossorigin="anonymous">

<!--<link href="/docs/4.5/dist/css/bootstrap.min.css" rel="stylesheet" integrity="sha384-9aIt2nRpC12Uk9gS9baDl411NQApFmC26EwAOH8WgZl5MYYxFfc+NcPb1dKGj7Sk" crossorigin="anonymous"> -->

    <!-- Favicons -->
	<link rel="apple-touch-icon" href="/docs/4.5/assets/img/favicons/apple-touch-icon.png" sizes="180x180">
	<link rel="icon" href="/docs/4.5/assets/img/favicons/favicon-32x32.png" sizes="32x32" type="image/png">
	<link rel="icon" href="/docs/4.5/assets/img/favicons/favicon-16x16.png" sizes="16x16" type="image/png">
	<link rel="manifest" href="/docs/4.5/assets/img/favicons/manifest.json">
	<link rel="mask-icon" href="/docs/4.5/assets/img/favicons/safari-pinned-tab.svg" color="#563d7c">
	<link rel="icon" href="/docs/4.5/assets/img/favicons/favicon.ico">
	<meta name="msapplication-config" content="/docs/4.5/assets/img/favicons/browserconfig.xml">
	<meta name="theme-color" content="#563d7c">


    <style>
      .bd-placeholder-img {
        font-size: 1.125rem;
        text-anchor: middle;
        -webkit-user-select: none;
        -moz-user-select: none;
        -ms-user-select: none;
        user-select: none;
      } 

      @media (min-width: 768px) {
        .bd-placeholder-img-lg {
          font-size: 3.5rem;
        }
      }
    </style>
    <!-- Custom styles for this template -->
    <link href="jumbotron.css" rel="stylesheet">
  </head>
  <body>

<?php  require 'common.php'; ?>


   
<!-- Opening Database Connection -->
<?php
	ConnectToDB();
	$pg_conn=$GLOBALS['conn']
?>
<!--  -->
<main role="main">

  <div class="container bg-success" >
  <h2>Stock Portfolio Management</h2>
  </div>

  <!-- Main jumbotron for a primary marketing message or call to action -->
    <div class="container bg-warning">
      <h3>OpenPosition</h3>
	  
	  <?php
		echo "Today is " . date("l"). ", ". date("Y-m-d h:m") ;
		?>
    </div>

	<br>
  <div class="container">

	<?php

		$sql="SELECT * FROM tblportfolio where ac='Nilesh'";
		$result = $pg_conn->query($sql);
		printTable("start","");
		$h1 = "ic Code,Stock Name,Start Date,Qty,Buy Price,Date Today,CMP,Inv Amt,Value Now,PL,PLP,Day Holding";
		printTable("h-raw",$h1);
		

		if ($result->num_rows > 0) 
		{
		  // output data of each row
		  while($row = $result->fetch_assoc()) 
		  {
			  
			echo "<tr>";
			echo "  <td>". $row["icCode"]. "</td>";
			echo "  <td>". $row["stName"]. "</td>";
			echo "  <td>". $row["sDate"]. "</td>";
			echo "  <td>". $row["Qty"]. "</td>";
			echo "  <td align='right'>". number_format($row["bPrice"],2). "</td>";
			echo "  <td>". $row["uDate"]. "</td>";
			echo "  <td align='right'>". number_format($row["uPrice"],2). "</td>";
			echo "  <td align='right'>". number_format($row["invAmt"],2). "</td>";
			echo "  <td align='right'>". number_format($row["valAmt"],2). "</td>";
			echo "  <td align='right'>". number_format($row["pl"],2). "</td>";
			echo "  <td align='right'>". number_format($row["plp"],2). "</td>";
			echo "  <td>".  "</td>";
			echo "</tr>      ";
		  }
		} 
		else 
		{
		  //echo "0 results";
		}
		printTable("end","");
	 ?>

<?php

$sql="SELECT * FROM tblGoogleNews";
$result = $pg_conn->query($sql);
printTable("start","");
//$h1 = "nsecode,name,title,desc,link";
$h1 = "nsecode,title";
printTable("h-raw",$h1);


if ($result->num_rows > 0) 
{
  // output data of each row
  while($row = $result->fetch_assoc()) 
  {

	$l = "<a href='%s' target='_blank'>Click Here</a>";
	$l1 = sprintf($l, $row["newsLink"]);

	echo "<tr>";
	echo "  <td>". $row["nseCode"]. "</td>";
	//echo "  <td>". $row["newsMedia"]. "</td>";
	echo "  <td>". $row["newsTitle"]. "<hr>".$row["newsDesc"].$l1. "</td>";

	
	
	echo "</tr>      ";
  }
} 
else 
{
  //echo "0 results";
}
printTable("end","");
?>

    <hr>

  </div> <!-- /container -->

</main>


<!-- Opening Database Connection -->
<?php
	$conn->close();
?>
<!--  -->

<footer class="container">
  <p>&copy; rcPro.in 2017-2020</p>
</footer>
<script src="https://code.jquery.com/jquery-3.5.1.slim.min.js" integrity="sha384-DfXdz2htPH0lsSSs5nCTpuj/zy4C+OGpamoFVy38MVBnE+IbbVYUew+OrCXaRkfj" crossorigin="anonymous"></script>
      <script>window.jQuery || document.write('<script src="/docs/4.5/assets/js/vendor/jquery.slim.min.js"><\/script>')</script><script src="/docs/4.5/dist/js/bootstrap.bundle.min.js" integrity="sha384-1CmrxMRARb6aLqgBO7yyAxTOQE2AKb9GfXnEo760AUcUmFx3ibVJJAzGytlQcNXd" crossorigin="anonymous"></script></body>
</html>

