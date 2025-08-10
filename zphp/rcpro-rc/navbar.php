<?php
function showNavBar()
{
?>
  <nav class="navbar navbar-expand-md navbar-light bg-light">
    <a class="navbar-brand" href="#">rcPro.in</a>
    <button class="navbar-toggler" type="button" data-toggle="collapse" data-target="#navbarSupportedContent" aria-controls="navbarSupportedContent" aria-expanded="false" aria-label="Toggle navigation">
      <span class="navbar-toggler-icon"></span>
    </button>
    <div class="collapse navbar-collapse" id="navbarSupportedContent">
      <!-- mr-auto is responsible for form displaying in right -->
      <ul class="navbar-nav mr-auto">
        <li class="nav-item active">
          <a class="nav-link" href="/localhost">Home <span class="sr-only">(current)</span></a>
        </li>
        <li class="nav-item">
          <a class="nav-link" href="#">Link</a>
        </li>
        <li class="nav-item dropdown">
          <a class="nav-link dropdown-toggle" href="#" id="navbarDropdown" role="button" data-toggle="dropdown" aria-haspopup="true" aria-expanded="false">
            More
          </a>
          <div class="dropdown-menu " aria-labelledby="navbarDropdown">
            <a class="dropdown-item disabled " href="#">Option 1</a>
            <a class="dropdown-item disabled " href="#">Option 2</a>
            <div class="dropdown-divider"></div>
            <a class="dropdown-item disabled " href="#">Option 3</a>
          </div>
        </li>
        <li class="nav-item">
          <a class="nav-link disabled" href="#">Contacts</a>
        </li>
      </ul>
      <div class="bg-dark text-white">
        <script>
          document.write(Date());
        </script>
      </div>
      <!--
    <form class="form-inline my-2 my-lg-0">
      <input class="form-control mr-sm-2" type="search" placeholder="Search" aria-label="Search">
      <button class="btn btn-outline-success my-2 my-sm-0" type="submit">Search</button>
    </form>
    -->
    </div>
  </nav>
<?php
}
?>

<?php
function showLeftMenu()
{
?>

  <p><a href="#">Goal</a></p>
  <p><a href="#">Tasks</a></p>
  <p><a href="#">Daily Routine</a></p>
  <p><a href="#">Trading Rituals</a></p>
  <p><a href="#">Missions</a></p>
  <p><a href="#">Contacts</a></p>

<?php
}
?>

<?php
function ShowRightMenu()
{
?>

  <p><a href="#">Rita</a></p>
  <p><a href="#">Raghvendra</a></p>
  <p><a href="#">Jigayanshu</a></p>
  <p><a href="#">Viraj</a></p>
  <p><a href="#">Father</a></p>
  <p><a href="#">Mother</a></p>
  <p><a href="#">Sunita</a></p>
  <p><a href="#">Kamlesh</a></p>
  <p><a href="#">Kritika</a></p>

<?php
}
?>

<?php

function showLinks($g)
{

  echo "<h5 class='bg-info text-white'>$g</h5>";
  $conn=$GLOBALS['conn'];
  $sql = "SELECT * from tblapplink where grp='$g'";
  #echo $sql;
  $result = $conn->query($sql);
  if ($result->num_rows > 0) {
    while ($row = $result->fetch_assoc()) 
    {
      $l = $row["applink"];
      $c = $row["appname"];
      echo "<a target=_blank href='$l'> $c </a><br>" ;
    }
  }
}

function addlink($link)
{
  $conn=$GLOBALS['conn'];
  $link=$link . "||||";
  $a=explode("|",$link);
  #print_r($a);
  $g=$a[0];
  $d=$a[1];
  $l=$a[2];
  $r=$a[3] . "Remark";
  #print("$g $d $l $r");
  $sql="insert into tblapplink(grp,appname,applink,remark) values(?,?,?,?)";
  $stmt = $conn->prepare($sql);
  $stmt->bind_param("ssss", $g, $d, $l,$r);
  
  if ($stmt->execute())
  {
  echo "New records created successfully";
  }
  else
  {
    echo $stmt->error;
  }
  $stmt->close();
  
  
}

?>