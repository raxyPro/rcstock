function loadexpdates()
{
    ochtml=getURL("/exp_dates","expiryDatesContainer");
    //alert(ochtml)
    
}
function loadoc()
{
    alert("Loading Option Chain...");
    ochtml=getURL("/option_chain","optionChainContainer");
    alert(ochtml)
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
            document.getElementById(containerId).innerHTML = data;
        })
        .catch(error => {
            console.error('Fetch error:', error);
        });
}