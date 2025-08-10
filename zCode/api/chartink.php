
<?php
/*
This page is made to test the data coming from chartink website as webhook_url
    1.ci_test.html
    2.chartink.php*/
/*

6array(6) {
["alert_name"]=>
string(13) "chartink test"
["scan_name"]=>
string(4) "Test"
["scan_url"]=>
string(29) "22-ema-short-imposrtasnt-list"
["stocks"]=>
string(5) "Test1"
["triggered_at"]=>
string(7) "1:45 pm"
["webhook_url"]=>
string(59) "https://chartink-69458.fsirebaseio.com/ema_5_min_short.json"
}
This Page is Called at 2020/12/16, 09:30:47am

*/

//echo "hi d";
//echo $_POST['txt1'];
function method1()
{
	$json=file_get_contents("php://input");
	echo $json;
	die;
	//$payload=json_decode($json,true);
	$payload=json_decode($json);
	$arrlength = count($payload);
	echo $arrlength;

	var_dump($payload);
	print $payload->{'scan_url'}; // 12345
	echo chr(13);



	ob_start();
	var_dump($payload);
	$pl = ob_get_clean();
	echo $pl;

	//$pl = var_dump($payload);
	//echo $pl["alert_name"];



	$dt = date("Y/m/d");
	$tm = date("h:i:sa");
	$mes= sprintf('This Page is Called at %s, %s', $dt, $tm) ;

	echo $mes;

	$fp = fopen('data.txt', 'a');//opens file in append mode
	fwrite($fp, $mes);



	fwrite($fp, '<br>POST Data');
	foreach($_POST as $key=>$value)
	{
		echo "<br>";
		echo($key . "-" . $value);
		fwrite($fp, $value);
	}
	fwrite($fp, '<br>Get Data');
	foreach($_GET as $key=>$value)
	{
		echo "<br>";
		echo($key . "-" . $value);
		fwrite($fp, $value);
	}

	fwrite($fp, "writing the payload");
	fwrite($fp, $pl);

	fclose($fp);
}

function method2()
{
	$json=file_get_contents("php://input");
	echo $json;
	//$payload=json_decode($json,true);
	$payload=json_decode($json);
	$arrlength = count($payload);
	echo "no of record in array $arrlength\n";

	var_dump($payload);
	print $payload->{'scan_url'}; // 12345
	echo chr(13);



	ob_start();
	var_dump($payload);
	$pl = ob_get_clean();
	echo $pl;

	//$pl = var_dump($payload);
	//echo $pl["alert_name"];


	
	$dt = date("Y/m/d");
	$tm = date("h:i:sa");
	$mes= "\n--------------\nThis Page is Called at $dt, $tm \n----------------".PHP_EOL ;

	echo $mes;

	$fp = fopen('data.txt', 'a');//opens file in append mode
	fwrite($fp, $mes);



	fwrite($fp, "Writing the input json",PHP_EOL );
	fwrite($fp, $json);

	fclose($fp);
}

function method3()
{
	$json=file_get_contents("php://input");
	//echo $json;
	//$payload=json_decode($json,true);
	$payload=json_decode($json);
	$arrlength = count($payload);
	echo "no of record in array $arrlength\n";
	foreach ($payload as $key => $value) 
	{
		echo $value->stocks . "\n";
	}
}
//method1();
method2();
//method3();
?>