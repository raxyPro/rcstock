<?php

// show trade portfolio
function showPFTrade($st)
{

    $pg_conn = $GLOBALS['conn'];
    $sql = "select * from tbltradepos where status='Active'";
    //echo $sql;
    $res = $pg_conn->query($sql);
    if ($res==false) 
    {
        echo "Error message = ". mysqli_error($pg_conn);
        die();
    }
    showPFTradeHeader();
    if ($res->num_rows > 0) {
        while ($row = $res->fetch_assoc()) {
            $id=$row['id'];
            $pos=$row['id'];
            $zd=$row['id'];
            $cont=$row['id'];
            $qty=$row['id'];
            $price=$row['id'];
            $cmp=$row['id'];
            $tget=$row['id'];
            $sl=$row['id'];
            $pl=$row['id'];
            $plp=$row['id'];
            $remk=$row['id'];

            echo "<tr>";
            echo "<td>$id</th>";
            echo "<th>$pos</th>";
            echo "<th>$zd</th>";
            echo "<th>$qty</th>";
            echo "<th>$cont</th>";
            echo "<th>$price</th>";
            echo "<th>$cmp</th>";
            echo "<th>$tget</th>";
            echo "<th>$sl</th>";
            echo "<th>$pl</th>";
            echo "<th>$plp</th>";
            echo "<th>$remk</th>";
            
            echo "<tr/>";
        }
    }
    echo "</table>";
}

function showPFTradeHeader()
{
    echo "<table class='table'>";
    echo "<tdead>";
    echo "<th>id</th>";
    echo "<th>Pos</th>";
    echo "<th>ZeroDha-Key</th>";
    echo "<th>IC-Contract</th>";
    echo "<th>Qty</th>";
    echo "<th>Price</th>";
    echo "<th>CMP</th>";
    echo "<th>Target</th>";
    echo "<th>PL</th>";
    echo "<th>PLP</th>";
    echo "<th>Remark</th>";
    echo "<thead/>";
}