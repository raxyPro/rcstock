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
	#echo "Connected Successfully";
  $GLOBALS['conn']=$conn;
}


function PrintNavBar()
{
echo "<nav class='navbar navbar-expand-md navbar-dark fixed-top bg-dark'>
  <a class='navbar-brand' href='#'>Navbar</a>
  <button class='navbar-toggler' type='button' data-toggle='collapse' data-target='#navbarsExampleDefault' aria-controls='navbarsExampleDefault' aria-expanded='false' aria-label='Toggle navigation'>
    <span class='navbar-toggler-icon'></span>
  </button>

  <div class='collapse navbar-collapse' id='navbarsExampleDefault'>
    <ul class='navbar-nav mr-auto'>
      <li class='nav-item active'>
        <a class='nav-link' href='rc.php'>Home <span class='sr-only'>(current)</span></a>
      </li>
      <li class='nav-item active'>
        <a class='nav-link' href='packing.php'>Packing</a>
      </li>
    </ul>
	<!--
    <form class='form-inline my-2 my-lg-0'>
      <input class='form-control mr-sm-2' type='text' placeholder='Search' aria-label='Search'>
      <button class='btn btn-outline-success my-2 my-sm-0' type='submit'>Search</button>
    </form>
	-->
  </div>
  <div class='bg-light'>
  <span class='text-primary'>Packing for India</span>
  </div>
</nav>";
}

function printTable($tt,$d)
{
  if ($tt=="start")
  {
  echo "<table class='table table-bordered table-hover table-sm'> ";
  //echo "<table border=1 style='margin: 5px'>";
  }
  if ($tt=="end")
  {
  echo "</table>";
  }

  if ($tt=="h-raw")
  {
    $a = explode(",",$d); // split the string to array
    echo "<thead class='thead-dark'><tr bgcolor=#3383FF	 style='color: white'>";      
    for ($x=0; $x < count($a);$x++)
    {
      echo "<th>".$a[$x]."</th>";
    }
    echo "</tr></thead>";      
  }
  
}
?>