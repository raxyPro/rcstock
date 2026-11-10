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
    const base_url = "http://127.0.0.1:5000";
    fetch(base_url + "/orders/data")
        .then(response => {
            if (!response.ok) {
                throw new Error("Network response was not ok");
            }
            return response.json();
        })
        .then(data => {
            renderOrdersTable(data.orders || [], document.getElementById("ordersContainer"));
            document.getElementById("order_book_status").innerHTML = `Loaded ${data.count || 0} orders.`;
        })
        .catch(error => {
            console.error("Fetch error:", error);
            document.getElementById("order_book_status").innerHTML = "Failed to load orders.";
        });
}

function loadStrategy()
{
    document.getElementById("strategyContainer").innerHTML = "";
    document.getElementById("strategy_status").innerHTML = "Loading strategy...";
    getURL("/strategy","strategyContainer","strategy_status");
}

function renderOrdersTable(orders, container) {
    if (!orders || orders.length === 0) {
        container.innerHTML = "<div class='w3-panel w3-pale-yellow w3-border w3-round'>No orders found.</div>";
        return;
    }

    const preferred = ["odt", "oid", "ic", "cont", "act", "qty", "avgp", "sts", "ac", "skey"];
    const labelMap = {
        odt: "Time",
        oid: "Order ID",
        ic: "Symbol",
        cont: "Contract",
        act: "Side",
        qty: "Qty",
        avgp: "Avg Price",
        sts: "Status",
        ac: "Account",
        skey: "Strategy"
    };

    const first = orders[0] || {};
    const keys = preferred.filter(k => k in first).concat(Object.keys(first).filter(k => !preferred.includes(k)));

    const table = document.createElement("table");
    table.className = "w3-table w3-bordered w3-striped w3-small";

    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    keys.forEach(key => {
        const th = document.createElement("th");
        th.className = "w3-padding";
        th.textContent = labelMap[key] || key;
        headRow.appendChild(th);
    });
    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    orders.forEach(row => {
        const tr = document.createElement("tr");
        keys.forEach(key => {
            const td = document.createElement("td");
            td.className = "w3-padding";
            const value = row[key] == null ? "" : String(row[key]);
            if (key === "sts") {
                const badge = document.createElement("span");
                badge.className = `w3-tag w3-round ${statusClass(value)}`;
                badge.textContent = value || "-";
                td.appendChild(badge);
            } else if (key === "act") {
                const badge = document.createElement("span");
                badge.className = `w3-tag w3-round ${sideClass(value)}`;
                badge.textContent = value || "-";
                td.appendChild(badge);
            } else {
                td.textContent = value;
            }
            tr.appendChild(td);
        });
        tbody.appendChild(tr);
    });
    table.appendChild(tbody);

    container.appendChild(table);
}

function statusClass(status) {
    const s = (status || "").toLowerCase();
    if (s.includes("execut")) return "w3-green";
    if (s.includes("cancel") || s.includes("reject") || s.includes("fail")) return "w3-red";
    if (s.includes("pend")) return "w3-amber";
    return "w3-blue";
}

function sideClass(side) {
    const s = (side || "").toLowerCase();
    if (s === "buy") return "w3-green";
    if (s === "sell") return "w3-red";
    return "w3-blue";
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
