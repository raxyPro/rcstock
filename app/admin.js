let apiLock = false;
function init() {
    //alert("init called");
    }

function openBreezeLink() {
    window.open("https://api.icicidirect.com/apiuser/login?api_key=y6W095C7%3d29181%24pJ480750n6%60b1334z", "_blank");
}

function deleteFirstRow(tableId) {
    let table = document.getElementById(tableId);
    if (table && table.rows.length > 1) {
        table.deleteRow(1);
    }
}

function callBreezeAPI(par) {
    if (apiLock) {
        alert("API is busy. Please wait.");
        return;
    }
    document.getElementById("span_"+par).innerHTML = "Processing..."+par;
    let url = "http://127.0.0.1:5000/adminService?par=" + par;
    let data = getFormData();
    //alert(JSON.stringify(data));
    data['par'] = par;
    getDataPost(url, par, data, load_callBreezeAPI);
}

function load_callBreezeAPI(par, data, tm) {
    //alert("respnose recieved: " + data);
    let response;

    try {
        response = JSON.parse(data);
    } catch (err) {
        console.error("Failed to parse JSON:", err);
        return;
    }

    const setElem = (id, val) => {
        const el = document.getElementById(id);
        if (el) el.innerHTML = val;
    };

    setElem("span_api", par);
    setElem("span_time", tm);
    setElem(`span_${par}`, `${response.status} : ${response.line}`);
    setElem("txtout", JSON.stringify(response, null, 2));

    if (response.data !== "") 
        {

        setElem("res_dttm", new Date().toLocaleString());
        setElem("response", response.status === "OK" ? response.data : "Error: " + response.data);


    }
}


