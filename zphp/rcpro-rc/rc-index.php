<!--MasterData-->
<html>

<head>
  <meta charset="utf-8">
  <meta http-equiv="Cache-Control" content="no-cache" />


  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="">
  <meta name="author" content="Raxy James">
  <meta name="generator" content="Raxy James">
  <title>rcpro.in(Dev) Projects</title>

  <script src="rc-index.js?dd=dd"></script>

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
</head>

<body>
  <h1 class="bg-light text-center">Rax Systems</h1>

  <?php
  #echo $_SERVER['DOCUMENT_ROOT']; // get root folder of /
  #echo getcwd(); // get current working directory
  ?>

  <?php


  require '../php-lib/db-lib.php';
  ConnectToDB();
  require 'navbar.php';
  require 'raxtrade.php';
  showNavBar();

  // Processing form post
  if (isset($_POST['txtlink'])) {
    $link = $_POST['txtlink'];
    addlink($link);
  }

  ?>


  <div class="container-fluid text-center">
    <div class="row content" style="min-height:600">
      <div class="col-sm-2 sidenav">
        <?php showLeftMenu(); ?>
      </div>
      <div class="col-sm-8 text-left ">


        <div class="bg-secondary text-white">
          <form name=frmlink method="POST" action="rc-index.php">
            <h5 style="display:inline">Bookmarks:</h5>
            <!--Local|Intelligent DashBoard|http://localhost/p/rcpro.in/rcpro-ng/iDashBoard.php-->
            <input type="textbox" style="width:80%" name="txtlink" value="">
            <button  onclick="javascript:ShowAddForm()">Add New</button>
          </form>
        </div>

        <br>
        
        <div class="row"><!-- Start Row for Book Marks -->
          <div class="col-sm-3 ">
            <?php showLinks("Local"); ?>
          </div>
          <div class="col-sm-3  ">
            <?php showLinks("Production"); ?>
          </div>
          <div class="col-sm-3  ">
            <?php showLinks("Google Doc"); ?>
          </div>
          <div class="col-sm-3  ">
            <?php showLinks("Trading"); ?>
          </div>

        </div> <!-- end row -->
        <br>
        <div class="row"><!-- Start Row for Book Marks -->
          <div class="col-sm-3 ">
          <?php showLinks("Daily Routine"); ?>
          </div>
          <div class="col-sm-3  ">
            <?php showLinks("Links"); ?>
          </div>
          <div class="col-sm-3  ">
            <?php showLinks("Tech"); ?>
          </div>
          <div class="col-sm-3  ">
          </div>          
        </div> <!-- end row -->



        <div class="row"><!-- Start Row for Open Position -->
          <div class="col-sm-12">
            <?php 
            
            ?>
          </div>
        </div> <!-- end row -->

      </div>

      <div class="col-sm-2 sidenav">
        <?php showRightMenu(); ?>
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