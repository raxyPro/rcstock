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
  

   
<!-- Opening Database Connection -->
<?php
	$h = $_SERVER['SERVER_NAME'];
	if ($h == 'rcpro.in')
	{
		$servername="localhost";
		$username="rcprhkdi_rax";
		$password="HostingSQL00$";
		$database = "rcprhkdi_rcpro";
	}
	else
	{
		$servername="localhost";
		$username="rax";
		$password="512";
		$database = "rcpro";
	}
	$conn = new mysqli($servername,$username,$password,$database);
	if ($conn->connect_error)
	{
		die("connection failed :" . $conn->connect_error);
	}
	echo "Connected Successfully";
?>
<!--  -->
<main role="main">

  <div class="container bg-dark">
	<row>
     <a href="rc.php">Home </a>
	 <row>
  </div>

  <!-- Main jumbotron for a primary marketing message or call to action -->
    <div class="container">
      <h3>Stock WatchList Management</h3>
	  <p>
	  <?php
		echo "Today is " . date("l"). ", ". date("Y-m-d") ;
		?>
    </div>
	<p>
	this is change
	this is more change
	this is change from windows 1
	this is change Simpel Change
	i am doing more changes here
	</p>

  <div class="container">
    <!-- Example row of columns -->
	<?php


		function PrintTaskBlock($conn,$r)
		{
			$g=$r['tgrp'];
			echo "<div class='col-sm-6'>";
			$newBtn="<a href='#'>New</a>";
			$allBtn="<a href='#'>All-Task</a>";
			echo "<b>".$g ." " .$newBtn ." " .$allBtn ."</b>";
			$sql="SELECT * FROM task where tgrp='".$g."' limit 5";
			$result = $conn->query($sql);
			echo "<table class='table table-bordered table-sm'>";
			echo "<thead>";
			echo "<tr>";
			echo "<th scope='col' width='05%'>#</th>";
			echo "<th scope='col' width='55%'>Task</th>";
			echo "<th scope='col' width='20%'>Remark</th>";
			echo "<th scope='col' width='20%'>Action</th>";
			echo "</tr>";
			echo "</thead>";
			echo "<tbody>";
			$editBtn="<a href='#'>Edit</a>";
			$doneBtn="<a href='#'>Done</a>";
			$c=0;
			if ($result->num_rows > 0) 
			{
				// output data of each row
				while($row = $result->fetch_assoc()) 
				{
					echo "<tr>";
					echo "<th scope='row'></th>";
					echo "<td>". $row["tdesc"]   ."</td>";
					echo "<td>". $row["tremark"] ."</td>";
					echo "<td>". $editBtn ." " .$doneBtn ."</td>";
					echo "</tr>";
					$c=$c+1;
					if ($c>5) break;
				}
			} 			
			echo "</tbody>";
			echo "</table>";
			echo "</div>";
		}
		
		$lcount=0;
		$sql="SELECT distinct tgrp FROM task";
		$result = $conn->query($sql);
		$tot = $result->num_rows;
		$lcount=$tot / 2;
		//if (($tot % 3)>0)  { $lcount=$lcount+1;	}
		//echo $lcount;
		$c=0;

		for ($x = 0; $x <= $lcount; $x++) 
		{
			
			echo "<div class='row'>";
			$row = $result->fetch_assoc();
			PrintTaskBlock($conn,$row);
			$row = $result->fetch_assoc();
			PrintTaskBlock($conn,$row);
			//$row = $result->fetch_assoc();
			//PrintTaskBlock($conn,$row);
			
			echo "</div>";
		}
			

		$sql="SELECT * FROM wl where tgrp='Finance'";
		$result = $conn->query($sql);
		if ($result->num_rows > 0) 
		{
		  // output data of each row
		  while($row = $result->fetch_assoc()) 
		  {
			echo "<tr>";
			echo "  <td>". $row["tdesc"]. "</td>";
			echo "  <td>". $row["tremark"]. "</td>";
			echo "</tr>      ";
		  }
		} 
		else 
		{
		  //echo "0 results";
		}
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
  <p>&copy; Company 2017-2020</p>
</footer>
<script src="https://code.jquery.com/jquery-3.5.1.slim.min.js" integrity="sha384-DfXdz2htPH0lsSSs5nCTpuj/zy4C+OGpamoFVy38MVBnE+IbbVYUew+OrCXaRkfj" crossorigin="anonymous"></script>
      <script>window.jQuery || document.write('<script src="/docs/4.5/assets/js/vendor/jquery.slim.min.js"><\/script>')</script><script src="/docs/4.5/dist/js/bootstrap.bundle.min.js" integrity="sha384-1CmrxMRARb6aLqgBO7yyAxTOQE2AKb9GfXnEo760AUcUmFx3ibVJJAzGytlQcNXd" crossorigin="anonymous"></script></body>
</html>
