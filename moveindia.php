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
	<script src="extensions/editable/bootstrap-table-editable.js"></script>
<!--<link href="/docs/4.5/dist/css/bootstrap.min.css" rel="stylesheet" integrity="sha384-9aIt2nRpC12Uk9gS9baDl411NQApFmC26EwAOH8WgZl5MYYxFfc+NcPb1dKGj7Sk" crossorigin="anonymous"> -->
    <!-- Favicons -->
	
	<!--
	references
	https://mdbootstrap.com/docs/jquery/tables/editable/
	-->

    
    <!-- Custom styles for this template -->
    <link href="jumbotron.css" rel="stylesheet">
  </head>
  <body>
  
<?php include 'common.php' ?>
<?php PrintNavBar(); ?>

  
  
  

<!--  -->
<main role="main">

  <!-- Main jumbotron for a primary marketing message or call to action -->
  <div class="jumbotron">
    <div class="container">
      <h3>Packing for India</h3>
	  <p>
	  <?php
		echo "Today is " . date("Y-m-d") . "<br>";
		echo "Today is " . date("l");
		?>
    </div>
  </div>

  <div class="container">
    <!-- Example row of columns -->
	<?php include 'dbconn.php' ?>

	
	<form name=PageAction action="moveindia.php">
		<input type=hidden name=act>
	</form>
	
	<?php
	
		echo "<table class='table table-bordered table-sm'>";
		echo "<thead>";
		echo "<tr>";
		echo "<th scope='col' width='5%'>#</th>";
		echo "<th scope='col' width='10%'>Group</th>";
		echo "<th scope='col' width='30%'>Task</th>";
		echo "<th scope='col' width='35%'>Remark</th>";
		echo "<th scope='col' width='10%'>Action</th>";
		echo "</tr>";
		echo "</thead>";
		echo "<tbody>";
			
		$sql="SELECT * FROM task where tgrp='MoveIndia'";
		$result = $conn->query($sql);
		if ($result->num_rows > 0) 
		{
		  // output data of each row
		  while($row = $result->fetch_assoc()) 
		  {
			$saveAction="<a href=''>Save<a>";
			$delAction="<a href=''>Del<a>";
			echo "<tr>";
			echo "  <td>". $row["id"]. "</td>";
			echo "  <td>". $row["tgrp"]. "</td>";
			echo "  <td contenteditable='true'>". $row["tdesc"]. "</td>";
			echo "  <td contenteditable='true'>". $row["tremark"]. "</td>";
			echo "  <td >" .$saveAction ."|" .$delAction ."</td>";
			echo "</tr>";
		  }
		} 
		else 
		{
		  //echo "0 results";
		}
		echo "</tbody>";
		echo "</table>";
		echo "</div>";
	 ?>
	


    <hr>

  </div> <!-- /container -->

</main>


<!-- Opening Database Connection -->
<?php 
	$conn->close();
?>
<!--  -->
<?php require 'footer.php' ?>

	  
</body>
</html>
