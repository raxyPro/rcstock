<?php
echo "Calling API Function ";
echo "<br>";
// set post fields
$post = [
    'alert_str' => '{"stocks":"BAJAJ-AUTO,DELTACORP,TVSMOTOR,MARICO,INDIACEM,EICHERMOT,INDHOTEL,PIDILITIND,TITAN","trigger_prices":"3971.7,303.1,568.25,583.25,199.3,2895.95,215.2,2482.1,2398.1","triggered_at":"9:45 am","scan_name":"Bollinger band + RSI Hour For BTST Buy","scan_url":"bollinger-band-rsi-hour-for-btst-buy","alert_name":"Alert for Bollinger band + RSI Hour For BTST Buy","webhook_url":"https:\/\/rcpro.in\/api\/chartink.php"}',
    'param1' => 'param1'  // this parameter is future use
];

$ch = curl_init('http://127.0.0.1:5000/parse_ci_alert');
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_POSTFIELDS, $post);

// execute!
$response = curl_exec($ch);

// close the connection, release resources used
curl_close($ch);

// do anything you want with your response
var_dump($response);
echo $response;

?>