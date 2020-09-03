<?php

// show trade portfolio
function showPFTrade($st)
{

    $pg_conn = $GLOBALS['conn'];
    //$sql = "select * from tbltradepos where status='Active'";
    $sql = "select * from tbltradepos ";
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
            $pos=$row['pos'];
            $zd=$row['zdsym'];
            $cont=$row['cont'];
            $qty=$row['qty'];
            $price=$row['bprice'];
            $cmp=$row['cprice'];
            $tget=$row['target'];
            $sl=$row['sl'];
            $pl=0;
            $plp=0;
            $remk='';

            echo "<tr>";
            echo "<td>$id</td>";
            echo "<td>$pos</td>";
            echo "<td>$zd</td>";
            echo "<td>$qty</td>";
            echo "<td>$cont</td>";
            echo "<td>$price</td>";
            echo "<td>$cmp</td>";
            echo "<td>$tget</td>";
            echo "<td>$sl</td>";
            echo "<td>$pl</td>";
            echo "<td>$plp</td>";
            echo "<td>$remk</td>";
            
            echo "</tr>";
        }
    }
    echo "</table>";
}

function showPFTradeHeader()
{
    echo "<table class='table-sm table-bordered'>";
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
    echo "</thead>";
}