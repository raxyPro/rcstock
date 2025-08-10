<?php


$h = $_SERVER['SERVER_NAME'];
$c = "www.rcpro.in";

if (strpos($h, $c) !== false) 
{
    echo 'true';
}

?>