<!--MasterData-->
<html>

<head>
    <meta charset="utf-8">
    <meta http-equiv="Cache-Control" content="no-cache" />


    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Raxy James">
    <meta name="generator" content="Raxy James">
    <title>rcpro.in - Live Trade</title>

</head>

<body>

<h1>Trade Positions</h1>

<?php
// Opening Database Connection
$servername="localhost";
$username="rax";
$password="512";
$database = "rcpro";
$conn = new mysqli($servername,$username,$password,$database,3406);
if ($conn->connect_error)
{
    die("connection failed :" . $conn->connect_error);
}
echo "Connected Successfully";
?>

<form name=frmtrade action="trade.php" method="POST">
<table border=1>
<tr>
<td>ID</td><td>New</td>
</tr>
<tr>
<td>Trade</td><td><input type="textbox" size=50 name=txtTrade></td>
</tr>
</tr>
<tr>
<td>Strategy</td><td><input type="textbox" size=50 name=txtSt></td>
</tr>

<tr>
<td>Contracts</td><td>
<textarea id=txtCont rows="4" cols="50"></textarea>
</td>
</tr>
<tr>
<td></td><td>
<input type=button name=btnclear value="Clear">
<span>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;</span>
<input type=button name=btnsave value="Save">
</td>
</tr>
</table>
</form>

<?
//fetch trade Position

?>
<table border=1 width="1024px">
<tr>
<td>ID</td>
<td>Trade</td>
<td>Strategy</td>
<td>Contract</td>
<td>Entry</td>
<td>Exit/CMP</td>
<td>Status</td>
</tr>




</table>



</body>

</html>