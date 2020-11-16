<?php

echo "hi";
echo "<br>";
$v="request_token";

$config_path="C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\config\\";
$daily_token_file= $config_path . "request_token.txt";
//Token_uKrZOEnmvUdFL4MOvL3mAI0t5pcQC9CC_
echo $daily_token_file;
echo "<br>";
if (isset($_GET[$v])) 
{
    $at = $_GET[$v];
    echo $at;
    echo "<br>";
    $myfile = fopen($daily_token_file, "w") or die("Unable to open file!");
    fwrite($myfile, "RequestToken_".$at."_");
    fclose($myfile);
    echo "<br>";
    echo "file written";
}
else
{
    echo "Variables not set";
}

?>
