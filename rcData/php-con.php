<?php

function ConnectToDB()
{
  $h = $_SERVER['SERVER_NAME'];
  $c = "rcpro.in";
  
  if (strpos($h, $c) !== false)  // this is very trickly !==
  {
		$servername="localhost";
		$username="rcprhkdi_rax";
		$password="HostingSQL00$"; 
		$database = "rcprhkdi_rcpro";
	}
	else
	{
		$servername="localhost:3406";
		$username="root";
		$password="512";
		$database = "mysql";
	}
	
	#echo $servername;
	$conn = new mysqli($servername,$username,$password,$database);
	if ($conn->connect_error)
	{
		die("connection failed :" . $conn->connect_error);
	}
	#echo "Connected Successfully";
  $GLOBALS['conn']=$conn;
}

?>