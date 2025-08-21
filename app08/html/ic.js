function loadexpdates()
{
    ochtml=getURL("/exp_dates","expiryDatesContainer");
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

// Using then() chaining with arrow functions and error handling
function getURL(url, containerId) 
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
            document.getElementById("exp_dt_status").innerHTML = "Option Chain Loaded";
        })
        .catch(error => {
            console.error('Fetch error:', error);
        });
}