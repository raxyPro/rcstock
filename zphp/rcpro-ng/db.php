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
    $reqm = $_SERVER["REQUEST_METHOD"];
    require '../php-lib/common.php';
    require '../php-lib/db-lib.php';
    ConnectToDB();
    $pg_conn = $GLOBALS['conn'];
    
    ?>


    <!-- Opening Database Connection -->

    <!--  -->


    <?php
    $q = "";
    $tblsel = "";
    if (isset($_POST['btngotable'])) {
        $q = isset($_POST['seltable']) ? (string)$_POST['seltable'] : 'no';
        $q = ltrim(rtrim($q));
        echo "table was selected" . $q;
        $tblsel = $q;
        $q = "select * from ". $q;
    }

    if (isset($_POST['btnseldb'])) {
        $q = isset($_POST['selquery']) ? (string)$_POST['selquery'] : 'no';
        $q = ltrim(rtrim($q));
        echo "select button was pressed" . $q;
    }

    if (isset($_POST['btndb'])) {
        $q = isset($_POST['qry']) ? (string)$_POST['qry'] : 'no';
        $q = ltrim(rtrim($q));
    }


    ?>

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
        <form name=frmdb method=POST action="db.php">

            <div class="form-group">
                <button name="btnint" class="btn btn-success" onclick="window.location.href=db.php">Reload Page</button>
                <br>
                <select name="seltable" id="seltable">
                    <?php

                    $sql = "SELECT Table_name as TablesName from information_schema.tables where table_schema = 'rcpro';";
                    $result = mysqli_query($pg_conn, $sql);
                    while ($row = mysqli_fetch_array($result)) {
                        $t = $row["TablesName"];
                        if ($t == $tblsel) {
                            echo "<option selected>";
                        } else {
                            echo "<option>";
                        }
                        echo $t;
                        echo "</option>";
                    }

                    ?>
                </select>
                <button type="submit" name="btngotable" class="btn btn-primary">Go</button>

                <select name="selquery" id="selquery">
                    <?php
                    $sql = "select * from logquery order by id desc";
                    $result = mysqli_query($pg_conn, $sql);
                    while ($row = mysqli_fetch_array($result)) {
                        echo "<option>";
                        echo $row["qry"];
                        echo "</option>";
                    }

                    ?>
                </select>

                <script>
                    function copyQuery() {
                        //document.getElementsByName('qry').innertext = "test";
                        document.getElementById("qry").value = document.getElementById("selquery").value;
                        //alert(document.getElementById("qry").value);
                        return false;
                    }
                </script>


                <button type="submit" name="btnseldb" class="btn btn-primary">Select</button>
                <button name="btncopy" class="btn btn-danger" onclick="return copyQuery()">Copy</button>

                <p>
                    <h2>Enter Query:</h2>
                </p>
                <textarea class="form-control" rows="2" name="qry" id="qry"><?php echo $q ?></textarea>
                <br>
                <button type="submit" name="btndb" class="btn btn-primary">Submit</button>
            </div>
        </form>
    </div>

    <div class="container-fluid">
        <!-- Main jumbotron for a primary marketing message or call to action -->
        <?php

        if ($q <> '') {
            //echo ($q);
            $q_r = explode(" ", $q);
            $GOOD_QUERY = TRUE;
            foreach ($q_r as $q1) {
                if (strtoupper($q1) == "UPDATE") {
                    echo "wrong query update found";
                    $GOOD_QUERY = FALSE;
                }
                if (strtoupper($q1) == "DELETE") {
                    echo "wrong query DELETE found";
                    $GOOD_QUERY = FALSE;
                }
                if (strtoupper($q1) == "TRUNCATE") {
                    echo "wrong query TRUNCATE found";
                    $GOOD_QUERY = FALSE;
                }
                //code to be executed; 
            }
            if ($GOOD_QUERY) {
                echo "<br>Proceesing Query";
                //get results from database

                try {
                    $result = mysqli_query($pg_conn, $q);
                } catch (Exception $e) {
                    echo 'Caught exception: ',  $e->getMessage(), "\n";
                    exit();
                }
                if ($result) {
                    //echo "this query has result";
                    $stmt = $pg_conn->prepare("INSERT INTO logquery (qry,dt) VALUES (?,?)");
                    $d = date("Y-m-d h:m");
                    $stmt->bind_param("ss", $q, $d);
                    $stmt->execute();
                } else {
                    echo "this query does not have result";
                    exit();
                }
                $all_property = array();  //declare an array for saving property

                //showing property
                echo '<table class="data-table table">
                        <tr class="data-heading">';  //initialize table tag
                while ($property = mysqli_fetch_field($result)) {
                    echo '<td>' . $property->name . '</td>';  //get field name for header
                    array_push($all_property, $property->name);  //save those to array
                }
                echo '</tr>'; //end tr tag

                //showing all data
                while ($row = mysqli_fetch_array($result)) {
                    echo "<tr>";
                    foreach ($all_property as $item) {
                        echo '<td>' . $row[$item] . '</td>'; //get items using property value
                    }
                    echo '</tr>';
                }
                echo "</table>";
            }
        } else {
            echo "no query was given";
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