
<?php
//http://www.hackingwithphp.com/15/10/2/your-first-curl-scripts
// simple curl call

/* API Calling from PHP */
function test()
{
    $curl = curl_init();
    $url="http://localhost/p/rcpro.in/api/ic_call.php";
    $url = "https://www.screener.in/company/BLS/consolidated/";
    curl_setopt ($curl, CURLOPT_URL, $url);
    curl_exec ($curl);
    curl_close ($curl);

// no print but result in string
/*
    $curl = curl_init();
    curl_setopt ($curl, CURLOPT_URL, $url);
    curl_setopt($curl, CURLOPT_RETURNTRANSFER, 1);

    $result = curl_exec ($curl);
    curl_close ($curl);
    print $result;
  */
}
test();
?>

<form method=POST action="https://api.icicidirect.com/apiuser/tradelogin">
<input type=hidden name="AppKey" value="RaxIC">
<input type=submit>
</form>

