<?php
  require '../php-lib/common.php';
  require '../php-lib/db-lib.php';
  ConnectToDB();
  $pg_conn=$GLOBALS['conn'];
?>

<?php

$req="";
if (isset($_POST['req']))
{
    $req=$_POST['req'];
}

if  ($req=="getform")
{
echo getAddForm();
}

if  ($req=="valnc")
{

    //echo var_dump($_POST);
    $nc= $_POST['txtnc'];
    if ($nc=="" or $nc=="undefined")
    {
        echo "Invalid Input";
    }
    else
    {
    echo getStockName($nc);
    }

}

if  ($req=="addform")
{
    echo "add form event called";
    echo var_dump($_POST);
}

if  ($req=="getlist")
{
    //echo "getlist event called";
    getTradeList();

}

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
                "<th>Action</th>".
                "</tr>";

        while($row = $result->fetch_assoc())
        {
            $hide ="style=visibility:hidden";
            $id=$row['id'];
            $n =   $row['nsecode'];
            $n_i = "<input type=textbox value=$n id=txtnc_$id>";
            $ps =   $row['pos'];
            $ps_i = "<input type=textbox value=$ps id=txtps_$id>";
             echo "<tr>".
             "<td>$id</td>".
            "<td> <span class=disp_$id>$n</span><span $hide class=edit_$id>$n_i</span> </td>".
            "<td> <span class=disp_$id>$ps</span><span $hide class=edit_$id>$ps_i</span> </td>".
            "<td><input type=button class=btnedit id=btn_e_$id value=Edit></td>".
            "</tr>";
        }

        $n_a = "<input type=textbox id=txtnc_n> ";
        $ps_a = "<input type=textbox id=txtps_n>";

        echo "<tr>".
                "<td>New</td>".
                "<td>$n_a</td>".
                "<td>$ps_a</td>".
                "<td><input type=button id=btnsave_new value=Save><input type=button id=btnclear_new value=Clear></td>".
                "</tr>";

        echo "</table>";
    }
    else
    {
        return "Stock Not Found";
    }
}


function getfiled()
{
echo "hi";
//$n$n_i

}

function getAddForm()
{

$frmhtml="
<form name=frm1 action='#' method='POST'>
<table border=1>
<tr>
<td>ID</td><td>New</td>
</tr>
<tr>
<td>Category</td><td><input type='textbox' size=20 name=txtcat></td>
</tr>
</tr>
<tr>
<td>Start Date</td><td><input type='textbox' size=10 name=txtdt></td>
</tr>
<tr>
<td>NSE Code</td><td><input type='textbox' size=20 name=txtnc>
<input type='button' value ='Validate' size=10 id=btnvalnc class=btn1/>
<div id=divvalnc></div>
</td>
</tr>

<tr>
<td>Action</td>
<td>
<select name=selbs>
<option>Buy</option>
<option>Sell</option>
</select>
</td>
</tr>

<tr>
<td>Qty</td><td><input type='textbox' size=20 name=txtq></td>
</tr>

<tr>
<td>Entry</td><td><input type='textbox' size=20 name=txtep></td>
</tr>

<tr>
<td>Remark</td><td>
<textarea name=txtremk rows='4' cols='50'></textarea>
</td>
</tr>

<tr>
<td>Status
</td>
<td>
<select name=selst>
<option>Active</option>
<option>Closed</option>
</select>
</td>
</tr>

<tr><td></td> <td><input type=button value='Submit' id=btnsubmit></td><td></td></tr>
<tr><td></td> <td><input type=button value='Cancel' onclick='javascript:cancelform()'></td><td></td></tr>

</select>
</td>
</tr>

</table>
</form>
";
return $frmhtml;
}

function getList()
{
$list="
<table border=1 width='1024px'>
<tr>
<td>ID</td>
<td>Category</td>
<td>Start Date</td>
<td>NSE Code</td>
<td>Action</td>
<td>Qty</td>
<td>Entry</td>
<td>PL</td>
<td>CMP/Exit Date</td>
<td>CMP/Close Price</td>
<td>Status</td>
<td>Remark</td>
</tr>
</table>
";

}


function getStockName($nc)
{
    $pg_conn=$GLOBALS['conn'];
    $sql="SELECT stName from tblstockmaster where nseCode='$nc'";
    //return $sql;
    $result = $pg_conn->query($sql);
    if ($result->num_rows > 0)
    {
        $row = $result->fetch_assoc();
        return $row['stName'];
    }
    else
    {
        return "Stock Not Found";
    }
}


?>


