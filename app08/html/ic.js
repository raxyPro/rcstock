function loadexpdates()
{
    ochtml=getURL("/exp_dates","expiryDatesContainer","");
    //alert(ochtml)
    
}
function loadoc()
{
    exp_dt=document.getElementById("expiryDate").value;
    //alert(exp_dt)
    document.getElementById("optionChainContainer").innerHTML = "";
    document.getElementById("exp_dt_status").innerHTML = "Loading options for expiry date: " + exp_dt;
    getURL("/option_chain?action=getoc&expiryDate=" + exp_dt,"optionChainContainer"),"exp_dt_status";
}

// open positions
function loadop()
{
    //alert("hi");
    document.getElementById("openPositionsContainer").innerHTML = "";
    document.getElementById("open_positions_status").innerHTML = "Loading open positions...";
    getURL("/open_positions","openPositionsContainer","open_positions_status");
    //alert(ochtml)
}


function loadOrders()
{
    document.getElementById("ordersContainer").innerHTML = "";
    document.getElementById("order_book_status").innerHTML = "Loading orders...";
    getURL("/orders","ordersContainer","order_book_status");
}

function loadStrategy()
{
    document.getElementById("strategyContainer").innerHTML = "";
    document.getElementById("strategy_status").innerHTML = "Loading strategy...";
    getURL("/strategy","strategyContainer","strategy_status");
}

// Using then() chaining with arrow functions and error handling
function getURL(url, containerId,statusID) 
{
    base_url = "http://127.0.0.1:5000";
    fetch(base_url + url)
        .then(response => {
            if (!response.ok) {
                throw new Error('Network response was not ok');
            }
            return response.text();
        })
        .then(data => {
            //alert(data)
            document.getElementById(containerId).innerHTML = data;
            if (statusID !== "") {
                document.getElementById(statusID).innerHTML = "Data loaded successfully.";
            }
        })
        .catch(error => {
            console.error('Fetch error:', error);
        });
}