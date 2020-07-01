<!-- database explorer -->
<html lang="en">

<head>
    <meta charset="utf-8">
    <meta http-equiv="Cache-Control" content="no-cache" />
    <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
    <meta name="description" content="">
    <meta name="author" content="Raxy James">
    <meta name="generator" content="Raxy James">
    <title>Database Explorer</title>

    <!-- Bootstrap core CSS -->
    <link rel="stylesheet" href="/p/bs-lib/css/bootstrap.min.css">

    </style>
    <!-- Custom styles for this template -->
    <style>
        table {
            font-family: "verdana", sans-serif;
            font-size: 14px;
        }

        h1 {
            background-color: #004e79;
            color: white;
            font-family: "AcuminPro-Regular", sans-serif;
            font-size: 24px;
        }

        h2 {
            background-color: #A6A1A0;
            color: white;
            font-family: "AcuminPro-Regular", sans-serif;
            font-size: 18px;
        }

        .tbl_news {
            width: 80%;
        }
    </style>

    <script>
    </script>

</head>

<body>

    <?php
    require 'common.php';
    ConnectToDB();
    $pg_conn = $GLOBALS['conn'];
    require 'com-stock.php';
    ?>


    <!-- Opening Database Connection -->

    <!--  -->

    <div class="container-fluid pt-3">
        <span>
            <h1>Database query</h1>
        </span>
        <?php
        echo "Today is " . date("l") . ", " . date("Y-m-d h:m");
        ?>
    </div>
    <br>
    <div class="container-fluid">
    <form name=frmdb method=POST actino=db.php">
    <div class="form-group">
    <label for="query"><h2>Enter Query:</h2></label>
    <textarea class="form-control" rows="2" id="qry"></textarea>
    <br>
    <button type="submit" name="btndb" class="btn btn-primary">Submit</button>
    </div>        
    </form>
    </div>

    <div class="container-fluid">    
        <!-- Main jumbotron for a primary marketing message or call to action -->
        <?php

        if ($_POST["btndb"])
        {
            echo ($_POST["qry"]);
        }
        ?>


    </div> <!-- /container -->




    <!-- Opening Database Connection -->
    <?php
    $conn->close();
    ?>
    <!--  -->

    <footer class="container-fluid">
        <p>&copy; rcPro.in 2017-2020</p>
    </footer>
    </div>
    <script src="https://code.jquery.com/jquery-3.5.1.slim.min.js" integrity="sha384-DfXdz2htPH0lsSSs5nCTpuj/zy4C+OGpamoFVy38MVBnE+IbbVYUew+OrCXaRkfj" crossorigin="anonymous"></script>
    <script>
        window.jQuery || document.write('<script src="/docs/4.5/assets/js/vendor/jquery.slim.min.js"><\/script>')
    </script>
    <script src="/docs/4.5/dist/js/bootstrap.bundle.min.js" integrity="sha384-1CmrxMRARb6aLqgBO7yyAxTOQE2AKb9GfXnEo760AUcUmFx3ibVJJAzGytlQcNXd" crossorigin="anonymous"></script>
</body>

</html>