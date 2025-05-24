<?php

// show trade portfolio
function showPFTrade($st)
{
    $h1 = "id,tradekey,iccode,datestart,nsecode,cont,zdsym,pos,qty,bprice,target,sl,dateclose,cprice,status,reason_enter,reason_close,lesson,pl,plp,aplp,traderemark";
    $cdet = explode(",", $h1);
    $h2 = "id,cont,pos,qty,bprice,target,sl,cprice";
    $csum = explode(",", $h2);
    #print_r($h1);
    $pg_conn = $GLOBALS['conn'];
    //$sql = "select * from tbltradepos where status='Active'";
    $sql = "select $h1 from tbltradepos ";
    //echo $sql;
    $res = $pg_conn->query($sql);
    if ($res == false) {
        echo "Error message = " . mysqli_error($pg_conn);
        die();
    }
    echo "<style> td{ font-size: 13px;}</style>";
    echo "<style> th{ font-size: 13px;}</style>";
    showPFTradeHeader($csum);
    if ($res->num_rows > 0) {
        while ($row = $res->fetch_assoc()) {
            $id = $row['id'];
            echo "<tr>";
            $l = count($csum);
            for ($x = 0; $x < $l; $x++) {
                $cn = $csum[$x];
                echo "<td>$row[$cn]</td>";
            }
            echo "<td><button onclick='javascript:DisplayDetail($id)'>View</button></td>";
            echo "<td><button onclick='javascript:DisplayEditForm($id)'>Edit</button></td>";

            echo "</tr>";
        }
    }
    echo "</table>";
}

function showPFTradeHeader($cols)
{
    echo "<table class='table-sm table-bordered'>";
    echo "<tdead>";


    $l = count($cols);

    for ($x = 0; $x < $l; $x++) {
        echo "<th>$cols[$x]</th>";
    }
    echo "</thead>";
}

function DisplayDetails($id)
{

    
    $h1 = "id,tradekey,iccode,datestart,nsecode,cont,zdsym,pos,qty,bprice,target,sl,dateclose,cprice,status,reason_enter,reason_close,lesson,pl,plp,aplp,traderemark";
    $cdet = explode(",", $h1);
    $pg_conn = $GLOBALS['conn'];
    $sql = "select $h1 from tbltradepos where id=$id";
    $res = $pg_conn->query($sql);
    if ($res == false) {
        echo "Error message = " . mysqli_error($pg_conn);
        die();
    }
    echo "<style> td{ font-size: 13px;}</style>";
    echo "<style> th{ font-size: 13px;}</style>";
    if ($res->num_rows > 0) 
    {
        while ($row = $res->fetch_assoc()) {
            $id = $row['id'];
            $det_HTML  =  "<table class='table'>" . "\n";
            $l = count($cdet);
            for ($x = 0; $x < $l; $x++) {
                $cn = $cdet[$x];
                $det_HTML = $det_HTML . "<tr><td>$cn</td><td>$row[$cn]</td></tr>" . "\n";
            }
            $det_HTML  =  $det_HTML . "</table>";
        }
    }     
    echo $det_HTML;
}

function DisplayEditForm($id)
{

    $h1 = "id,zdsym,target,sl,dateclose,cprice,status,reason_enter,reason_close,lesson,traderemark";
    $cdet = explode(",", $h1);
    $pg_conn = $GLOBALS['conn'];
    $sql = "select $h1 from tbltradepos where id=$id";
    $res = $pg_conn->query($sql);
    if ($res == false) {
        echo "Error message = " . mysqli_error($pg_conn);
        die();
    }
    echo "<style> td{ font-size: 13px;}</style>";
    echo "<style> th{ font-size: 13px;}</style>";
    if ($res->num_rows > 0) 
    {
        while ($row = $res->fetch_assoc()) {
            $id = $row['id'];
            echo "<form id=frmedit method=POST action='pf-watch.asp'>";
            echo "<input type=hidden id=act value='updatedata'>";
            echo "<table >" . "\n";
            $l = count($cdet);
            for ($x = 0; $x < $l; $x++) {
                $cn = $cdet[$x];
                echo "<tr><td>$cn</td><td><input type=text value='$row[$cn]'></td></tr>" . "\n";
            }
            $bs="<button onlick='javascript:submitform()'>Submit</button>";
            $bc="<button onlick='javascript:cancelform()'>Cancel</button>";
            echo "<tr><td>$bs</td><td>$bc</td></tr>" . "\n";
            echo "</table>";
            echo "</form>";
        }
    }     
    
}
            /*
            $id = $row['id'];
            $pos = $row['pos'];
            $zd = $row['zdsym'];
            $cont = $row['cont'];
            $qty = $row['qty'];
            $price = $row['bprice'];
            $cmp = $row['cprice'];
            $tget = $row['target'];
            $sl = $row['sl'];
            $pl = 0;
            $plp = 0;
            $remk = '';
            */
