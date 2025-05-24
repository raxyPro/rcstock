<?php
include("php-con.php");
?>

<?php
ConnectToDB();
$conn=$GLOBALS['conn'];
// Check connection
if ($conn->connect_error) {
    die("Connection failed: " . $conn->connect_error);
}

// Get all databases
$sql = "SHOW DATABASES";
$result = $conn->query($sql);

if ($result->num_rows > 0) {
    echo "<h2>Databases:</h2>";
    echo "<ul>";
    while ($row = $result->fetch_assoc()) {
        echo "<li>" . $row["Database"] . "</li>";
        
        // Get tables for each database
        $sql_tables = "SHOW TABLES FROM " . $row["Database"];
        $result_tables = $conn->query($sql_tables);
        
        if ($result_tables->num_rows > 0) {
            echo "<h3>Tables in " . $row["Database"] . "</h3>";
            echo "<ul>";
            while ($row_tables = $result_tables->fetch_assoc()) {
                // Change 'Tables' to the correct key
                $table_key = 'Tables_in_' . $row["Database"]; // Construct the key
                echo "<li>" . $row_tables[$table_key] . "</li>"; // Use the constructed key
            }
            echo "</ul>";
        }
    }
    echo "</ul>";
} else {
    echo "No databases found.";
}

$conn->close();
?>
