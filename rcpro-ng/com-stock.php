<?php
function ShowPortfolio($pmode)
{
    $pg_conn=$GLOBALS['conn'];
    if ($pmode=="O") 
    { 
        $h1 = "Stock Name,Start Date,Qty,Buy Price,CMP Date,CMP,Inv Amt,Value Now,PL,PLP,Day Holding ";
        $sql="SELECT * FROM tblportfolio p LEFT Join tblstockmaster s ON p.iccode = s.iccode where ac='Nilesh' and qsettle=0";
    }
    if ($pmode=="C") 
    { 
        $h1 = "Stock Name,Start Date,Qty,Buy Price,Sell Qty,Sell Price,PL,TAX,NET-PL,PLP,CMP Date,CMP ";
        $sql="SELECT * FROM tblportfolio where ac='Nilesh' and qsettle<>0";
    }    
    $result = $pg_conn->query($sql);
    #printTable("start","");
    printTable("h-raw",$h1);

    if ($result->num_rows > 0) 
    {
        // output data of each row
        $inv_tot = 0;
        $val_tot = 0;
        $pl_tot = 0;
        
        $tr_class="";
        while($row = $result->fetch_assoc()) 
        {
        $iccode=$row["icCode"];    
        $tax=0;
        $netpl =0;    
        $cmp_date = $row["uDate"];
        #$cmp_date = date($cmp_date)->format('d-m-Y');
        $inv_tot = $inv_tot + $row["invAmt"];    
        $val_tot = $val_tot + $row["valAmt"];    
        if ($pmode=="O")
        {
            $pl = ($row["uPrice"]-$row["bPrice"]) * $row["Qty"]; 
            $plp =  ($pl / ($row["bPrice"]  * $row["Qty"])) * 100 ;
            if ($pl <0) {$pl_color="red";$tr_class="table-danger";}
            if ($pl >=0) {$pl_color="green";$tr_class="table-success";}            
            $pl_tot = $pl_tot + $pl;
        }

        if ($pmode=="C")
        {
            $pl = ($row["sPrice"]-$row["bPrice"]) * $row["Qty"]; 
            $netpl = $pl;
            if ($pl <0) {$pl_color="red";}
            if ($pl >0) 
            {
                $pl_color="green";
                $tax = $pl * .1770;
                $netpl = $pl - $tax;
            }
            $plp =  ($netpl / ($row["bPrice"]  * $row["Qty"])) * 100 ;
            $pl_tot = $pl_tot + $pl;
        }

        //echo "<tr class='". $tr_class . "'>";
        echo "<tr>";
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
            echo "  <td align='right' style='color: ".$pl_color."'>". number_format($pl,2). "</td>";
            echo "  <td align='right' style='color: ".$pl_color."'>". number_format($plp,2). "%</td>";
            echo "  <td>".  "</td>";
        }
        if ($pmode=="C")
        {
            echo "  <td align='right'>". number_format($row["qSettle"]). "</td>";
            echo "  <td align='right'>". number_format($row["sPrice"],2). "</td>";
            echo "  <td align='right' style='color: ".$pl_color."'>". number_format($pl,2). "</td>";
            echo "  <td align='right' style='color: ".$pl_color."'>". number_format($tax,2). "</td>";
            echo "  <td align='right' style='color: ".$pl_color."'>". number_format($netpl,2). "</td>";
            echo "  <td align='right' style='color: ".$pl_color."'>". number_format($plp,2). "</td>";

            echo "  <td>". $cmp_date . "</td>";
            echo "  <td align='right'>". number_format($row["uPrice"],2). "</td>";
        }
        echo "</tr>";
        //$tr = sprintf("<tr id='%s'><td colspan=11>%s</td></tr>",$iccode,$iccode);
        if ($pmode=="O")
        {
            echo "<tr><td colspan=11>";
            echo "</td></tr>";
        }
    } 
    else 
    {
        //echo "0 results";
    }
    //- write the summary

    if ($pmode=="O")
    {
        $plp_tot=($pl_tot/$inv_tot) * 100;

        if ($pl_tot <0) {$pl_color="red";}
        if ($pl_tot >=0) {$pl_color="green";}
        echo "<tr>";
        echo "<td></td><td></td><td></td><td></td><td></td><td></td>";
        echo "<td align='right'>" . number_format($inv_tot,2)   . "</td>";
        echo "<td align='right'>" . number_format($val_tot,2)   . "</td>";
        echo "<td align='right' style='color: " .$pl_color. "'>". number_format($pl_tot,2)   ."</td>";      
        echo "<td align='right' style='color: " .$pl_color. "'>". number_format($plp_tot,2)   ."%</td>";
        echo "<td></td>";
        echo "<tr>";
    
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


function showPortfolioNewsAPI($newskey)
{
    $pg_conn=$GLOBALS['conn'];
	$sql=sprintf("SELECT * FROM tblnewsapi where newskey='%s'",$newskey);
	$result = $pg_conn->query($sql);
	printTable("start","");
	//$h1 = "nsecode,name,title,desc,link";
	$h1 = "'',nsecode,title";
	printTable("h-raw",$h1);

	if ($result->num_rows > 0) 
	{
	// output data of each row
	while($row = $result->fetch_assoc()) 
	{

		$l = "<a href='%s' target='_blank'>Click Here</a>";
		$l1 = sprintf($l, $row["url"]);
        $uimage=$row["urlimage"];
        echo "<tr>";
        echo sprintf("<td><img src='%s'></img></td>",$uimage);
		echo "  <td>". $row["urlimage"]. "</td>";
		//echo "  <td>". $row["newsMedia"]. "</td>";
		echo "  <td>". $row["title"]. "<hr>".$row["newsDesc"].$l1. "</td>";

		
		
		echo "</tr>      ";
	}
	} 
	else 
	{
	//echo "0 results";
	}
	#printTable("end","");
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
	#printTable("end","");
}
?>