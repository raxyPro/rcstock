function loadOptionChain()
{
    ochtml=getURL("/optionchain");
    alert(ochtml)
    
}
// Using then() chaining with arrow functions and error handling
function getURL(url) {
    fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error('Network response was not ok');
            }
            return response.text();
        })
        .then(data => {
            document.getElementById("content").innerHTML = data;
        })
        .catch(error => {
            console.error('Fetch error:', error);
        });
}

// Using async/await with try/catch - NOT USED STILL
async function getURLAsync(url) {
    try {
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }
        const data = await response.text();
        document.getElementById("content").innerHTML = data;
    } catch (error) {
        console.error('Fetch error:', error);
    }
}

// Using fetch with options and traditional function expressions - NOT USED STILL
function getURLWithOptions(url, options = {}) {
    fetch(url, options)
        .then(function(response) {
            if (!response.ok) {
                throw new Error('Network response was not ok');
            }
            // If expecting JSON, you might use response.json() instead.
            return response.text();
        })
        .then(function(data) {
            document.getElementById("content").innerHTML = data;
        })
        .catch(function(error) {
            console.error('Fetch error:', error);
        });
}

function loadhome() 
{
    document.getElementById("home").style.display = "block";
    document.getElementById("optionchain").style.display = "none";
    document.getElementById("openposition").style.display = "none";
    document.getElementById("orders").style.display = "none";
    html=getURL("127.0.0.1:5000/homeview")
}

function loadoptionchain() {
    document.getElementById("home").style.display = "none";
    document.getElementById("optionchain").style.display = "block";
    document.getElementById("openposition").style.display = "none";
    document.getElementById("orders").style.display = "none";
}

function loadopenposition() {
    document.getElementById("home").style.display = "none";
    document.getElementById("optionchain").style.display = "none";
    document.getElementById("openposition").style.display = "block";
    document.getElementById("orders").style.display = "none";
}

function loadorders() {
    document.getElementById("home").style.display = "none";
    document.getElementById("optionchain").style.display = "none";
    document.getElementById("openposition").style.display = "none";
    document.getElementById("orders").style.display = "block";
}
