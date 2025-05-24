<?php
include("config.php");
?>

<?php
// Display Today's Date and Time
echo "Today's Date and Time: " . date('Y-m-d H:i:s') . "<br>";
echo "Day: " . date('l') . "<br>";  // Full day name
echo "Month: " . date('F') . "<br>"; // Full month name
echo "Year: " . date('Y') . "<br>";
echo "Week Number: " . date('W') . "<br>";
echo "Day of the Year: " . date('z') . "<br>";
echo "Day of the Month: " . date('j') . "<br>";
echo "Time: " . date('h:i A') . "<br><br>";

// Fetch Historical Events for Today using Wikipedia API
function getHistoricalEvents() {
    // Get today's month and day
    $month = date('F');
    $day = date('j');

    // Prepare the Wikipedia API URL for today's historical events
    $url = "https://en.wikipedia.org/api/rest_v1/page/summary/$month_$day";

    // Use file_get_contents to fetch the API data
    $response = file_get_contents($url);

    // Check if the response is not empty
    if ($response !== false) {
        // Decode the JSON response
        $data = json_decode($response, true);
        // Check if the extract field exists in the response
        if (isset($data['extract'])) {
            echo "<h3>Historical Events on $month $day:</h3>";
            echo "<p>" . $data['extract'] . "</p>";
        } else {
            echo "<p>No historical events found for today.</p>";
        }
    } else {
        echo "<p>Unable to fetch historical events.</p>";
    }
}

// Call the function to display historical events
getHistoricalEvents();
ConnectToDB();
?>
