
<?php

// From URL to get webpage contents.

$url  ="https://api.kite.trade/orders/regular";

// Initialize a CURL session.
$ch = curl_init();


curl_setopt($ch, CURLOPT_HTTPHEADER, array('X-Kite-Version: 3','Authorization: token ntjirikhzleu7v2u:bjMl4mFghXuipCsQFWaO1eDXgsQ8sCQ4'));


// Return Page contents.
curl_setopt($ch, CURLOPT_RETURNTRANSFER, 1);

//grab URL and pass it to the variable.
curl_setopt($ch, CURLOPT_URL, $url);
curl_setopt($ch, CURLOPT_POST, 1);
curl_setopt($ch, CURLOPT_POSTFIELDS,"tradingsymbol=ACC&exchange=NSE&transaction_type=BUY&order_type=MARKET&quantity=1&product=MIS&validity=DAY");

$result = curl_exec($ch);

echo $result;

// Post Order
?>


<?php

// From URL to get webpage contents.

/*
$req="";
if (isset($_POST['req']))
{
    $req=$_POST['req'];
}

echo $req;


$url  ="https://api.kite.trade/portfolio/holdings";
$url = "https://api.kite.trade/instruments";
$url = "https://api.kite.trade/quote?i=NSE:INFY";
$url="https://api.kite.trade/quote/ohlc?i=NSE:INFY&i=BSE:SENSEX&i=NSE:NIFTY+50";
$url = "https://api.kite.trade/quote/ltp?i=NFO:INFY21JUN1000CE";
// Initialize a CURL session.
$ch = curl_init();


curl_setopt($ch, CURLOPT_HTTPHEADER, array('X-Kite-Version: 3','Authorization: token ntjirikhzleu7v2u:bjMl4mFghXuipCsQFWaO1eDXgsQ8sCQ4'));

// Return Page contents.
curl_setopt($ch, CURLOPT_RETURNTRANSFER, 1);

//grab URL and pass it to the variable.
curl_setopt($ch, CURLOPT_URL, $url);

$result = curl_exec($ch);

echo $result;

// Post Order
*/
?>


<html>
<head>
<title>ZeroDha Testing</title>
</head>
<body>
<a href=zerodha.php?req=getinst>get instrument</a>
</body>
</html>
