<!--MasterData-->
<html>

<head>
    <meta charset="utf-8">
    <meta http-equiv="Cache-Control" content="no-cache" />
    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Raxy James">
    <meta name="generator" content="Raxy James">
    <title>rcpro.in - Trading Home Page</title>
    <script>
    </script>

</head>

<body>

<?php
  require '../php-lib/common.php';
  require '../php-lib/db-lib.php';
  ConnectToDB();
  $pg_conn=$GLOBALS['conn'];
?>


<?php
    $sql="SELECT * from tbltradepos where status='Open' order by tradekey,sno ";
    $result = $pg_conn->query($sql);
?>

<table border=1>
<tr>
<td>sno</td>
<td>Key</td>
<td>SNO</td>
<td>Date Start</td>
<td>nse Code</td>
<td>Contract</td>
<td>Pos</td>
<td>Qty</td>
<td>bPrice</td>
<td>cPrice</td>
<td>cDate</td>
<td>PL</td>

</tr>



<?php

    if( $result == False )
    {
        die("result not found  ");
    }
    if ($result->num_rows == 0)
    {
        die("No Result Found");
    }


    $pkey = "";
    $pltot=0;
    $pltot1=0;
    while($row = $result->fetch_assoc())
    {
        $ckey=$row['tradekey'];

        if ($ckey <> $pkey and $pkey <> "")
        {
        printSubTotal($pltot);
        $pltot=0;
        }

        echo "<tr>";
        echo "<td>". $row['id'] . "</td>";
        echo "<td>". $row['tradekey'] . "</td>";
        echo "<td>". $row['sno'] . "</td>";
        echo "<td>". $row['datestart'] . "</td>";
        echo "<td>". $row['nsecode'] . "</td>";
        echo "<td>". $row['zd_cont'] . "</td>";
        echo "<td>". $row['pos'] . "</td>";
        echo "<td>". $row['qty'] . "</td>";
        echo "<td>". $row['bprice'] . "</td>";
        echo "<td>". $row['cprice'] . "</td>";
        echo "<td>". $row['cdate'] . "</td>";



        $q   = $row['qty'];
        $b   = $row['bprice'];
        $c   = $row['cprice'];
        $pl = $q * ($c-$b);
        $pltot = $pltot+ $pl;
        $pltot1 = $pltot1+ $pl;
        echo "<td>". $pl . "</td>";
        echo "</tr>";
        $pkey  = $ckey;
    }
    printSubTotal($pltot);
    printGrandTotal($pltot1);


?>
</table>

<?php
function  printSubTotal($pltot)
{
    $clr="";
    if ($pltot < 0)
    {
        $clr = "style='background-color:#FF0000'";
        //echo $clr;
    }
    else
    {
        $clr = "style='background-color:#00FF00'";
        //echo $clr;
    }


    echo "<tr><td colspan=11>Strategy Profit and Loss</td><td $clr>$pltot</td></tr>";
}

function  printGrandTotal($pltot1)
{

    $clr="";
    if ($pltot1 < 0)
    {
        $clr = "style='background-color:#FF0000'";
        //echo $clr;
    }
    else
    {
        $clr = "style='background-color:#00FF00'";
        //echo $clr;
    }

    echo "<tr><td colspan=11>Strategy Profit and Loss</td><td $clr>$pltot1</td></tr>";
}

?>

</body>
</html>