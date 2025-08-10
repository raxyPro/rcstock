<html>
   <head>
      <title>The jQuery Example</title>
      <script type = "text/javascript" src = "jq.js"> </script>

      <script type = "text/javascript">
         $(document).ready(function()
         {
            //document.write("Hello, World!");
            $("div").click(function(){alert ("hi");});

            $("#frm1").submit(function()
            {
              $.ajax({url: "taa.php", type:'POST',data:$('#frm1').serialize(),success: function(result)
              {
                alert(result);
                $("#div1").html(result);
              }});
            });

         });

      </script>
   </head>
<body>

<div >

</div>

<div id=div1>
form data
</div>

<form action="" id="frm1">
  First name: <input type="text" name="FirstName" value="Mickey"><br>
  Last name: <input type="text" name="LastName" value="Mouse"><br>
  <input type="submit" value="Submit">
</form>

</body>


</html>