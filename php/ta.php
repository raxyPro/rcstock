<html>
<head>
<title>2-Step Verification </title>
<link rel="stylesheet" type="text/css" href="style.css" charset="utf-8" />

<script src="jq.js"></script>
<script>

function get1(str)
{
    alert("hi");
    var xmlhttp = new XMLHttpRequest();
    xmlhttp.onreadystatechange = function()
    {
      if (this.readyState == 4 && this.status == 200)
      {
        alert(this.responseText);
      }
    };
    xmlhttp.open("GET", "taa.php?q=" + str, true);
    xmlhttp.send();
}

function post1(str)
{
    alert("hi");
    var xhttp = new XMLHttpRequest();
    xhttp.onreadystatechange = function()
    {
      if (this.readyState == 4 && this.status == 200)
      {
        alert(this.responseText);
      }
    };
    xhttp.open("POST", "taa.php", true);
    xhttp.setRequestHeader("Content-type", "application/x-www-form-urlencoded");
    xhttp.send("name=Henry");
}

</script>
</head>
<body>


<input type=button id=test onclick="javascript:get1('x')" value="get">
<form id="frm1" method="POST">
<input type=hidden name=name value="Rampal">
<input type=button id=test onclick="javascript:post1()" value="post">
<input type=submit id=test1 value="post1">
<input type=textbox id=test1 value="before change">
</form>

<script>
$(document).ready(function()
{
  $("test1").click(function()
  {
    alert("i am called?");
    $(this).hide();
  });
});

<script>

<nouse>
$("#frm1").submit(function(event){

$.ajax({
    type:'POST',
    url:'signup.php',
    data:$('#signupForm').serialize()+'&signup_submit=1',
    success:function(msg){
    }
});
</nouse>

</body>
</html>
