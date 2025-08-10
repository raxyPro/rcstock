<html lang="en">
  <head>
    <meta charset="utf-8">
	<meta http-equiv="Cache-Control" content="no-cache" />
    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Mark Otto, Jacob Thornton, and Bootstrap contributors">
    <meta name="generator" content="Jekyll v4.0.1">
    <title>rax Life Management</title>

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
  

  
   
  <nav class="navbar navbar-expand-md navbar-dark fixed-top bg-dark">
  <a class="navbar-brand" href="#">Navbar</a>
  <button class="navbar-toggler" type="button" data-toggle="collapse" data-target="#navbarsExampleDefault" aria-controls="navbarsExampleDefault" aria-expanded="false" aria-label="Toggle navigation">
    <span class="navbar-toggler-icon"></span>
  </button>

  <div class="collapse navbar-collapse" id="navbarsExampleDefault">
    <ul class="navbar-nav mr-auto">
      <li class="nav-item active">
        <a class="nav-link" href="rc.php">Home <span class="sr-only">(current)</span></a>
      </li>
      <li class="nav-item active">
        <a class="nav-link" href="packing.php">Packing</a>
      </li>
    </ul>
	<!--
    <form class="form-inline my-2 my-lg-0">
      <input class="form-control mr-sm-2" type="text" placeholder="Search" aria-label="Search">
      <button class="btn btn-outline-success my-2 my-sm-0" type="submit">Search</button>
    </form>
	-->
  </div>
  <div class="bg-light">
  <span class="text-primary">Task Manager</span>
  </div>
</nav>
<!-- Opening Database Connection -->
<?php

	$servername="localhost";
	$username="rax";
	$password="512";
	$database = "rcpro";
	$conn = new mysqli($servername,$username,$password,$database);
	if ($conn->connect_error)
	{
		die("connection failed :" . $conn->connect_error);
	}
	echo "Connected Successfully";
?>
<!--  -->
<main role="main">

  <!-- Main jumbotron for a primary marketing message or call to action -->
  <div class="jumbotron">
    <div class="container">
      <h3>rax Life Management</h3>
	  <p>
	  <?php
		echo "Today is " . date("Y-m-d") . "<br>";
		echo "Today is " . date("l");
		?>
    </div>
  </div>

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
			

				
		

		/*
		while($row = $result->fetch_assoc()) 
		{
			if ($c==0)
			{
				echo "<div class='row'>";
				echo "<div class='col-md-4'>";
				echo "<p>".htmlspecialchars($row['tgrp'])."</p>" ;
				echo "</div>";
				echo "</div>";
			}
		}		
		*/
		
		$sql="SELECT * FROM task where tgrp='Finance'";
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
