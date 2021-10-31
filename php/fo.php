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


<script type = "text/javascript" src = "jq.js">

function getfodata()
{
    var xhr = new XMLHttpRequest();
    xhr.open("POST", "https://reqbin.com/echo/post/json");
    xhr.setRequestHeader("Accept", "application/json");
    xhr.setRequestHeader("Content-Type", "application/json");

    xhr.onreadystatechange = function () {
       if (xhr.readyState === 4) {
          console.log(xhr.status);
          console.log(xhr.responseText);
       }};

    var data = `{
      "Id": 78912,
      "Customer": "Jason Sweet",
      "Quantity": 1,
      "Price": 18.00
    }`;

    xhr.send(data);
}
</script>

</head>

<body>

<h1>FO Stocks</h1>







</body>

</html>