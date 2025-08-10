<?php
  require '../php-lib/common.php';
  require '../php-lib/db-lib.php';
  ConnectToDB();
  $pg_conn=$GLOBALS['conn'];

?>

<?php



$pMode="None";
$srv="StockNotes";
if (isset($_POST['frmmode']))
{
$pMode=$_POST['frmmode'];
}

if ($pMode=="None")
{
    echo "Service" . $srv . " Called with No Request " .  date("l jS \of F Y h:i:s A");
}



if ($pMode=="saveaddform")
{
    $dt=$_POST['txtdt'];
    $nc=$_POST['txtnc'];
    $sn=$_POST['txtsn'];
    $ty=$_POST['selty'];
    if ($nc=="" or $sn=="" or $ty=="")
    {
        echo "Error|Invalid Input";
        die();
    }
    //echo "valnc " . $nc;
    $sql = "select * from tblstockmaster where nseCode='$nc'";
    //echo $sql;
    $res=$pg_conn->query($sql);
    if ($res and $res->num_rows > 0)
    {
        $row = $res->fetch_assoc();
        //echo "OK|". $row['stName'];
    }
    else
    {
        echo "Error|Invalid StockCode";
        die();
    }

    $sql = "insert into tblstocknotes(nseCode,noteDate,noteType,notes) values('$nc','$dt','$ty','$sn')";
    //echo $sql;
    $res=$pg_conn->query($sql);
    if ($res==TRUE)
    {
        echo "Record Inserted Successfully";
    }
    else
    {
        echo "Failure in Inserting Record". $pg_conn->error;
    }


}


if ($pMode=="valnc")
{
    $nc=$_POST['nsecode'];
    //echo "valnc " . $nc;
    $sql = "select * from tblstockmaster where nseCode='$nc'";
    //echo $sql;
    $res=$pg_conn->query($sql);
    if ($res and $res->num_rows > 0)
    {
        $row = $res->fetch_assoc();
        echo "OK|". $row['stName'];
    }
}
if ($pMode=="parsesn") // parse stock notess
{
    $sn=$_POST['stocknotes'];

    $sn1=explode("->",$sn);
    $l = $sn1[0];
    $l1=explode(",",$l);
    $dt = $l1[0];
    if ($dt=="" or $dt=="now")
    {
        $dt = Date("Y-M-d");

    }
    $grp = $l1[1];
    echo "OK|$dt|$grp|$sn1[1]";
    //echo $dt;
    //echo $grp;
    //echo "$sn1[1]";
}

?>