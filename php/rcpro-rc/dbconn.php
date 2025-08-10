	<?php

	$servername="localhost";
	$username="rax";
	$password="512";
	$database = "rcpro";
	$conn = new mysqli($servername,$username,$password,$database,3406);
	if ($conn->connect_error)
	{
		die("connection failed :" . $conn->connect_error);
	}
	//echo "Connected Successfully";
	?>