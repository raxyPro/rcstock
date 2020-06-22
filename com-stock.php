
<?php
function ShowPortfolio($pmode)
{
    $pg_conn=$GLOBALS['conn'];
    if ($pmode=="O") 
    { 
        $h1 = "ic Code,Stock Name,Start Date,Qty,Buy Price,CMP Date,CMP,Inv Amt,Value Now,PL,PLP,Day Holding ";
        $sql="SELECT * FROM tblportfolio where ac='Nilesh' and qsettle=0";
    }
    if ($pmode=="C") 
    { 
        $h1 = "ic Code,Stock Name,Start Date,Qty,Buy Price,Sell Qty,Sell Price,PL,PLP,CMP Date,CMP ";
        $sql="SELECT * FROM tblportfolio where ac='Nilesh' and qsettle<>0";
    }    
    $result = $pg_conn->query($sql);
    printTable("start","");
    printTable("h-raw",$h1);


    if ($result->num_rows > 0) 
    {
        // output data of each row
        while($row = $result->fetch_assoc()) 
        {
        
        $cmp_date = $row["uDate"];
            
        echo "<tr>";
        echo "  <td>". $row["icCode"]. "</td>";
        echo "  <td>". $row["stName"]. "</td>";
        echo "  <td>". $row["sDate"]. "</td>";
        echo "  <td>". $row["Qty"]. "</td>";
        echo "  <td align='right'>". number_format($row["bPrice"],2). "</td>";
        if ($pmode=="O")
        {
            echo "  <td>". $cmp_date . "</td>";
            echo "  <td align='right'>". number_format($row["uPrice"],2). "</td>";
            echo "  <td align='right'>". number_format($row["invAmt"],2). "</td>";
            echo "  <td align='right'>". number_format($row["valAmt"],2). "</td>";
            echo "  <td align='right'>". number_format($row["pl"],2). "</td>";
            echo "  <td align='right'>". number_format($row["plp"],2). "</td>";
            echo "  <td>".  "</td>";
        }
        if ($pmode=="C")
        {
            echo "  <td align='right'>". number_format($row["qSettle"]). "</td>";
            echo "  <td align='right'>". number_format($row["sPrice"],2). "</td>";
            echo "  <td align='right'>". number_format($row["pl"],2). "</td>";
            echo "  <td align='right'>". number_format($row["plp"],2). "</td>";
            echo "  <td>". $cmp_date . "</td>";
            echo "  <td align='right'>". number_format($row["uPrice"],2). "</td>";
        }
        echo "</tr>";
        }
    } 
    else 
    {
        //echo "0 results";
    }
    printTable("end","");
}

function ShowClosedPosition()
{
    $pg_conn=$GLOBALS['conn'];
    $sql="SELECT * FROM tblportfolio where ac='Nilesh'";
    $result = $pg_conn->query($sql);
    printTable("start","");
    $h1 = "ic Code,Stock Name,Start Date,Qty,Buy Price,Date Today,CMP,Inv Amt,Value Now,PL,PLP,Day Holding";
    printTable("h-raw",$h1);


    if ($result->num_rows > 0) 
    {
        // output data of each row
        while($row = $result->fetch_assoc()) 
        {
            
        echo "<tr>";
        echo "  <td>". $row["icCode"]. "</td>";
        echo "  <td>". $row["stName"]. "</td>";
        echo "  <td>". $row["sDate"]. "</td>";
        echo "  <td>". $row["Qty"]. "</td>";
        echo "  <td align='right'>". number_format($row["bPrice"],2). "</td>";
        echo "  <td>". $row["uDate"]. "</td>";
        echo "  <td align='right'>". number_format($row["uPrice"],2). "</td>";
        echo "  <td align='right'>". number_format($row["invAmt"],2). "</td>";
        echo "  <td align='right'>". number_format($row["valAmt"],2). "</td>";
        echo "  <td align='right'>". number_format($row["pl"],2). "</td>";
        echo "  <td align='right'>". number_format($row["plp"],2). "</td>";
        echo "  <td>".  "</td>";
        echo "</tr>      ";
        }
    } 
    else 
    {
        //echo "0 results";
    }
    printTable("end","");
}
function showPortfolioNews()
{
    $pg_conn=$GLOBALS['conn'];
	$sql="SELECT * FROM tblGoogleNews";
	$result = $pg_conn->query($sql);
	printTable("start","");
	//$h1 = "nsecode,name,title,desc,link";
	$h1 = "nsecode,title";
	printTable("h-raw",$h1);


	if ($result->num_rows > 0) 
	{
	// output data of each row
	while($row = $result->fetch_assoc()) 
	{

		$l = "<a href='%s' target='_blank'>Click Here</a>";
		$l1 = sprintf($l, $row["newsLink"]);

		echo "<tr>";
		echo "  <td>". $row["nseCode"]. "</td>";
		//echo "  <td>". $row["newsMedia"]. "</td>";
		echo "  <td>". $row["newsTitle"]. "<hr>".$row["newsDesc"].$l1. "</td>";

		
		
		echo "</tr>      ";
	}
	} 
	else 
	{
	//echo "0 results";
	}
	printTable("end","");
}
?>