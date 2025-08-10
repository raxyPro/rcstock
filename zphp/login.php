<?php
include("config.php");
if(!empty($_SESSION['iUserId']))
{
header("Location: device_confirmations.php");
}

include('class/userClass.php');
$userClass = new userClass();

require_once 'googleLib/GoogleAuthenticator.php';
$authenticator = new GoogleAuthenticator();
$secret = $authenticator->createSecret();

$errorMsgReg='';
$errorMsgLogin='';
if (!empty($_POST['loginSubmit']))
{
$emailId=$_POST['vEmailId'];
$password=$_POST['vPassword'];
if(strlen(trim($emailId))>1 && strlen(trim($password))>1 )
{
$userId=$userClass->userLogin($emailId,$password,$secret);
if($userId)
{

header("Location: device_confirmations.php");
}
else
{
$errorMsgLogin="Please check login details.";
}
}
}

if (!empty($_POST['signupSubmit']))
{
$username =$_POST['vUsername'];
$email =$_POST['vEmailId'];
$password = $_POST['vPassword'];
$name =$_POST['vFullName'];
$usernameCheck = preg_match('~^[A-Za-z0-9_]{3,20}$~i', $username);
$emailCheck = preg_match('~^[a-zA-Z0-9._-]+@[a-zA-Z0-9._-]+\.([a-zA-Z]{2,4})$~i', $email);
$passwordCheck = preg_match('~^[A-Za-z0-9!@#$%^&*()_]{6,20}$~i', $password);

if($usernameCheck && $emailCheck && strlen(trim($name))>0)
{

$uid=$userClass->userRegistration($username,$password,$email,$name,$secret);

if($uid)
{

header("Location: device_confirmations.php");
}
else
{
$errorMsgReg="Username or Email already exits.";
}

}
else
{
$errorMsgReg="Enter valid details.";
}
}

?>
<!DOCTYPE html>
<html>
<head>
<title>2-Step Verification </title>
<link rel="stylesheet" type="text/css" href="style.css" charset="utf-8" />
</head>
<body>
<div id="container">
<h1>2-Step Verification </h1>
<div id="login">
<h3>Login</h3>
<form method="post" action="" name="login">
<label>Username or Email</label>
<input type="text" name="vEmailId" autocomplete="off" />
<label>Password</label>
<input type="password" name="vPassword" autocomplete="off"/>
<div class="errorMsg"><?php echo $errorMsgLogin; ?></div>
<input type="submit" class="button" name="loginSubmit" value="Login">
</form>
</div>
<div id="signup">
<h3>Registration</h3>
<form method="post" action="" name="signup">
<label>Name</label>
<input type="text" name="vFullName" autocomplete="off" />
<label>Email</label>
<input type="text" name="vEmailId" autocomplete="off" />
<label>Username</label>
<input type="text" name="vUsername" autocomplete="off" />

<label>Password</label>
<input type="password" name="vPassword" autocomplete="off"/>
<div class="errorMsg"><?php echo $errorMsgReg; ?></div>
<input type="submit" class="button" name="signupSubmit" value="Signup">
</form>
</div>

</div>

</body>
</html>