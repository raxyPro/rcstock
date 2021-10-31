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
    $sql="SELECT id,nsecode,pos,qty,bprice,target,sl from tbltradepos limit 10";
    //return $sql;
    $result = $pg_conn->query($sql);
    if ($result->num_rows > 0)
    {

        echo "<table Border=0>".
                "<tr>".
                "<th>id</th>".
                "<th>nseCode</th>".
                "<th>Pos</th>".
                "</tr>";

        while($row = $result->fetch_assoc())
        {
            $hide ="style=visibility:hidden";
            $id=$row['id'];
            $n =   $row['nsecode'];
            $ps =   $row['pos'];
             echo "<tr>".
             "<td>$id</td>".
            "<td>$n</td>".
            "<td>$ps</td>".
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
