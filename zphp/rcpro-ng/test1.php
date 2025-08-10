<html>
<head></head>
<body>
<?php
//$url = 'http://www.example.com';
$url='https://www.nseindia.com/get-quotes/equity?symbol=ACC';
print_r(get_headers($url));

print_r(get_headers($url, 1));




foreach (getallheaders() as $name => $value) {
    echo "$name: $value";
	echo "<br>";
}
?>



</body>

</html>