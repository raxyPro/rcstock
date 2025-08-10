<?php

//The URL with parameters / query string.
//$url = 'http://google.com?id=1&name=wayne';
$url = "http://127.0.0.1:5000/getAccessToken?request_token=7i9rpTxJrMmznqeGKYK1mHmk3VVOkxFK";
//Once again, we use file_get_contents to GET the URL in question.
$contents = file_get_contents($url);

//If $contents is not a boolean FALSE value.
if($contents !== false){
    //Print out the contents.
    echo $contents;
}

?>