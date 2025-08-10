<!--MasterData-->
<html>

<head>
  <meta charset="utf-8">
  <meta http-equiv="Cache-Control" content="no-cache" />


  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="">
  <meta name="author" content="Raxy James">
  <meta name="generator" content="Raxy James">
  <title>rcpro.in(Dev)- Portfolio Watch</title>

  <script src="pf-watch.js?dd=dd"></script>

  <!-- Bootstrap core CSS -->
  <link rel="stylesheet" href="http://localhost/p/bs-lib/css/bootstrap.min.css">
  <script src="https://ajax.googleapis.com/ajax/libs/jquery/3.5.1/jquery.min.js"></script>
  <script src="http://localhost/p/bs-lib/js/bootstrap.min.js"></script>

  <!-- Custom styles for this template -->
  <style>
    .sidenav {
      padding-top: 20px;
      background-color: #f1f1f1;
      height: 800px;
    }

    /* Set black background color, white text and some padding */
    footer {
      background-color: #555;
      color: white;
      padding: 5px;
    }
  </style>
  <script>
    function DisplayDetail(id) 
    {
      var frm = document.getElementById("frmpage")
      frm.elements['act'].value="DisplayDetail";
      frm.elements['id'].value=id;
      frm.submit();
    }
    function DisplayEditForm(id) 
    {
      var frm = document.getElementById("frmpage")
      frm.elements['act'].value="DisplayEditForm";
      frm.elements['id'].value=id;
      frm.submit();
    }

  </script>

</head>

<body>
  <h5 class="bg-light text-center">Rax Portfolio Watch (Futture and Options and Cash)</h5>

  <?php
  #echo $_SERVER['DOCUMENT_ROOT']; // get root folder of /
  #echo getcwd(); // get current working directory
  ?>

  <?php

  require '../php-lib/db-lib.php';
  ConnectToDB();
  require 'navbar.php';
  require '../php-lib/raxtrade.php';
  //showNavBar();

  // Processing form post
  $act="";
  if (isset($_POST['act'])) {
    $act = $_POST['act'];
    $id = $_POST['id'];
  }
  ?>

<form id="frmpage" name="frmpage" method="POST" action="pf-watch.php">
<input type="hidden" name="act" id="act" value="">
<input type="hidden" name="id"  id="id" value="">
</form>

  <div class="container-fluid text-center">
    <div class="row content" style="min-height:600">

      <div class="col-sm-8">
        <?php showPFTrade("Active"); ?>
      </div>
      <div class="col-sm-4">
        <?php
        if ($act=="DisplayDetail")
        {
          DisplayDetails($id);
        }
        if ($act=="DisplayEditForm")
        {
          DisplayEditForm($id);
        }

        ?>
      </div>


    </div>
  </div>

  <footer class="container-fluid text-center bg-dark">
    <p>Footer Text</p>
  </footer>


</body>

</html>


<?php//listfiles(); ?>
<!--
        
        <div class="row" id="divfrm" style="display:none">
          <div class="col-sm-12">
            <div class="border bg-secondary text-white m-2 p-2">

              
            <form name=frmlink method="POST" action="rc-index.php">
                <label >Group:</label><input type="text" class="form-control" id="txtgroup" required>
                <label >Name:</label><input type="text" class="form-control" id="txtname" required>
                <label >Link:</label><input type="text" class="form-control" id="txtlink" required>
                <label >Remark:</label><input type="text" class="form-control" id="txtremk">
              <br><br>
              <span><button onclick="javascript:SaveLink()">Save</button></span>
              <span><button onclick="javascript:HideAddForm()">Cancel</button></span>
            </form>
            
      </div>
    </div>
  </div>

  -->