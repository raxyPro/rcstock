<?php //Query 

 //INSERT 
 $query = " INSERT INTO TradePosition ( id, tradekey, sno, iccode, datestart, nsecode, ic_cont, zd_cont, pos, qty, bprice, target, sl, dateclose, cprice, cdate, status, reason_enter, reason_close, lesson, pl, plp, aplp, traderemark )  VALUES ( '$id', '$tradekey', '$sno', '$iccode', '$datestart', '$nsecode', '$ic_cont', '$zd_cont', '$pos', '$qty', '$bprice', '$target', '$sl', '$dateclose', '$cprice', '$cdate', '$status', '$reason_enter', '$reason_close', '$lesson', '$pl', '$plp', '$aplp', '$traderemark' ) "; 
 $result = mysql_query($query); 

 if( $result )
 {
 	echo 'Success';
 }
 else
 {
 	echo 'Query Failed';
 }

 //SELECT 
 $query = " SELECT id, tradekey, sno, iccode, datestart, nsecode, ic_cont, zd_cont, pos, qty, bprice, target, sl, dateclose, cprice, cdate, status, reason_enter, reason_close, lesson, pl, plp, aplp, traderemark FROM TradePosition "; 
 $result = mysql_query($query); 

 if( $result )
 {
 	echo 'Success';
 }
 else
 {
 	echo 'Query Failed';
 }

 //UPDATE 
 $query = " UPDATE TradePosition SET  id = '$id',  tradekey = '$tradekey',  sno = '$sno',  iccode = '$iccode',  datestart = '$datestart',  nsecode = '$nsecode',  ic_cont = '$ic_cont',  zd_cont = '$zd_cont',  pos = '$pos',  qty = '$qty',  bprice = '$bprice',  target = '$target',  sl = '$sl',  dateclose = '$dateclose',  cprice = '$cprice',  cdate = '$cdate',  status = '$status',  reason_enter = '$reason_enter',  reason_close = '$reason_close',  lesson = '$lesson',  pl = '$pl',  plp = '$plp',  aplp = '$aplp',  traderemark = '$traderemark' WHERE col = val "; 
 $result = mysql_query($query); 

 if( $result )
 {
 	echo 'Success';
 }
 else
 {
 	echo 'Query Failed';
 }

 //DELETE 
 $query = " DELETE FROM TradePosition WHERE col = val "; 
 $result = mysql_query($query); 

 if( $result )
 {
 	echo 'Success';
 }
 else
 {
 	echo 'Query Failed';
 }

?>