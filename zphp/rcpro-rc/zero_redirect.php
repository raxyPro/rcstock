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
    echo "file written for request_token";



    //The URL with parameters / query string.
    //$url = 'http://google.com?id=1&name=wayne';
    $url = "http://127.0.0.1:5000/getAccessToken?request_token=$at";
    echo $url;
    //Once again, we use file_get_contents to GET the URL in question.
    $contents = file_get_contents($url);

    //If $contents is not a boolean FALSE value.
    if($contents !== false){
        //Print out the contents.
        echo "<br>";
        echo "below is the access token for the day"  . "<br>";
        echo $contents;
    }


}
else
{
    echo "Variables not set";
}
#hi
?>
