<?php
  require '../php-lib/common.php';
  require '../php-lib/db-lib.php';
  ConnectToDB();
  $pg_conn=$GLOBALS['conn'];
?>

<?php
getTradeList();
function getTradeList()
{
    $pg_conn=$GLOBALS['conn'];
    $sql="SELECT id,tradekey,zd_cont,pos,qty,bprice,cprice,status,datestart from tbltradepos where status='Open'
";
    //return $sql;
    $result = $pg_conn->query($sql);
    if ($result->num_rows > 0)
    {

        echo "<table Border=0>".
                "<tr>".
                "<th>id</th>".
                "<th>TradeKey</th>".
                "<th>Contact</th>".
                "<th>Pos</th>".
                "<th>Qty</th>".
                "<th>bPrice</th>".
                "<th>cPrice</th>".
                "<th>Status</th>".
                "<th>PL</th>".
                "<th>Remark</th>".
                "</tr>";

        while($row = $result->fetch_assoc())
        {
            $hide ="style=visibility:hidden";
            $id=$row['id'];
            $tk = $row['tradekey'];
            $ct = $row['zd_cont'];
            $ps = $row['pos'];
            $qt = $row['qty'];
            $bp = $row['bprice'];
            $cp = $row['cprice'];
            $st = $row['status'];
            $pl = $qt *  ($cp-$bp);
            $dts =   $row['datestart'];

             echo "<tr>".
             "<td>$id</td>".
            "<td>$tk</td>".
            "<td>$ct</td>".
            "<td>$ps</td>".
            "<td>$qt</td>".
            "<td>$bp</td>".
            "<td>$cp</td>".
            "<td>$st</td>".
            "<td>$pl</td>".
            "<td></td>".
            "</tr>";
        }
        echo "</table>";
    }
    else
    {
        return "Stock Not Found";
    }
}
?>
