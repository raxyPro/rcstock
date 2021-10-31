<!--MasterData-->
<html>

<head>
    <meta charset="utf-8">
    <meta http-equiv="Cache-Control" content="no-cache" />

    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Raxy James">
    <meta name="generator" content="Raxy James">
    <title>rcpro.in - Portfolio</title>
    <style>
    table {
      font-family: arial, sans-serif;
      border-collapse: collapse;
      width: 100%;
    }

    td, th {
      border: 1px solid #dddddd;
      text-align: left;
      padding: 8px;
    }

    tr:nth-child(even) {
      background-color: #dddddd;
    }
    </style>


</head>

<body>


<h1>FO Stocks</h1>
<div id=divtrdlist></div>

<div id=addform></div>  <!-- placeholder for form -->
<div id=addformres></div>  <!-- placeholder for form res-->
<div id=divtest></div>




<script type = "text/javascript" src = "jq.js"> </script>

<script type = "text/javascript">
 $(document).ready(function()
 {
    $.ajax({url: "trade_srv_enq.php",type:"POST",data:'req=getlist',success: function(data){$("#divtrdlist").html(data); }  });
    //alert("hi jquery onload");
    //document.write("Hello, World!");
    //$("div").click(function(){alert ("hi");});

    // get add form
    $(document).on( 'click','.btnedit', function()
    {
        //alert("modification button has been clicked");
        $i = (this.id);
        $id=$i.split("_")[2]
        $e1 = ".edit_" + $id;
        $d1 = ".disp_" + $id;
        //alert($e1);
        $($e1).css("visibility", "visible");
        $($d1).css("visibility", "hidden");

    });

$("#btn1").click(function()
{
    //alert("hi");
    $.ajax({url: "trade_srv.php",type:"POST",data:'req=getform',success: function(data){$("#addform").html(data); }  });
});

// Notes - since teh btnvalnc is dynamically generated statement the .on function is to be used to capture the click event
$(document).on( 'click','#btnvalnc', function ()
{
    //alert("hi");
    $.ajax({url: "trade_srv1.php",type:"POST",data:$('form').serialize()+'&req=valnc',success: function(data){$("#divvalnc").html(data); }  });
});

//$("form").submit(function()
$(document).on( 'click','#btnsubmit', function ()
{
    //alert("hi d");
    $("#divtest").text($("form").serialize());
    $.ajax({url: "trade_srv1.php", type:'POST',data:$('form').serialize()+'&req=addform',success: function(result)
  {
    //alert(result);
    $("#addformres").html(result);
  }});
});

});

</script>





</body>

</html>