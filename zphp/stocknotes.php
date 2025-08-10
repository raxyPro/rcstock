<!--MasterData-->
<html>

<head>
    <meta charset="utf-8">
    <meta http-equiv="Cache-Control" content="no-cache" />
    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Raxy James">
    <meta name="generator" content="Raxy James">
    <title>rcpro.in - Stock Notes</title>
    <script>
    //var d = new Date();
    //alert(d.toLocaleDateString());
    //alert(d.getFullYear() + "-" + d.getMonth() + "-" + d.getDay());

    function validateForm()
    {
        var frm;
        frm=document.getElementById("frmsn");
        if (frm.txtnc.value=="" || frm.txtdt.value=="" || frm.txtdt.frmtxtsn=="")
        {
            alert("One of the Data is Missing  is Missing");
            return false;
        }

    }
    function showAddform()
    {
    document.getElementById("frmsn").txtdt=
    document.getElementById("frmsn").frmmode.value="AddForm";
    document.getElementById("tblform").style.visibility="visible";

    }
    function submitAddform()
    {
        if (validateForm())
        {
        document.getElementById("frmsn").frmmode.value="saveaddform";
        document.getElementById("frmsn").submit();
        }
    }
    function cancelform()
    {
        document.getElementById("tblform").style.visibility="hidden";
    }

    </script>

</head>

<body>

<?php
  require '../php-lib/common.php';
  require '../php-lib/db-lib.php';
  ConnectToDB();
  $pg_conn=$GLOBALS['conn'];
  $pageMode="list";
  // list->default view AddSubmit->Submit for Add AddSave->Save the Add MasterData
  // EditSubmit->Submit for Edit EditSave->Save for Edit
  if (isset($_POST['frmmode']))
  {
    $pageMode=$_POST['frmmode'];
  }
  //echo $pageMode;
  if ($pageMode=="AddForm")
  {
    $nc = $_POST['txtnc'];
    $sn = $_POST['txtnotes'];
    if ($nc=="" or $sn=="")
    {
        echo "blank input found";
    }

  }
?>


<?php
    $sql="SELECT * from tblstocknotes";
    $result = $pg_conn->query($sql);
    $alink = "<a href='javascript:showAddform()'>Add</a>";
    //$alink = "";
?>
<!--menu -->


<!--menu-->
<table border=1>
<tr>
<td> <a href="stocknotes.php">Home</a></td>
<td> <?php echo $alink; ?></td>
</tr>
</table>


<br>
<table border=1 id=tblform style="visibility:hidden">
<form id=frmsn method=POST target="stocknotes.php" >
<input type="hidden" name=frmmode value="AddForm">
<tr><td>Nse Code</td><td><input type=text name=txtnc></td><br></td><td></td></tr>
<tr><td>Date</td><td><input type=text name=txtdt value="<?php echo Date('Y-M-d') ?>" > </td><br></td><td></td></tr>
<tr><td>Type</td><td>
<select name=selty>
<option>Analysis</option>
</select>
</td><br></td><td></td></tr>


<tr><td>Notes</td> <td>
<textarea name=txtnotes rows="4" cols="50"></textarea></td>
<td></td></tr>
<tr><td></td> <td><input type=button value="Submit" onClick="javascript:submitAddform()"></td><td></td></tr>
<tr><td></td> <td><input type=button value="Cancel" onclick="javascript:cancelform()"></td><td></td></tr>
</form>
</table>

<br>
<table border=1>
<tr>
<td>sno</td>
<td>nseCode</td>
<td>noteDate</td>
<td>noteType</td>
<td>notes</td>
<td>notesPrice</td>
<td>cmp</td>
<td>Remark</td>
<td>Action</td>
</tr>



<?php

    if( $result )
    {
        #echo "result  found  ";
        #echo ($result->num_rows);
    }
    else
    {
        echo "result not found  ";
    }

    if ($result->num_rows == 0)
    {
        die("No Result Found");
    }
    while($row = $result->fetch_assoc())
    {
        $elink="<a href=''>Edit</a><br><a href=''>Delete</a>";

        echo "<tr>";
        echo "<td>". $row['id'] . "</td>";
        echo "<td>". $row['nsecode'] . "</td>";
        echo "<td>". $row['notedate'] . "</td>";
        echo "<td>". $row['notetype'] . "</td>";
        echo "<td>". $row['notes'] . "</td>";
        echo "<td>". $row['noteprice'] . "</td>";
        echo "<td>". $row['cmp'] . "</td>";
        echo "<td>". $row['remark'] . "</td>";
        echo "<td>". $elink ."</td>";
        echo "</tr>";
    }

?>

</table>
</body>
</html>