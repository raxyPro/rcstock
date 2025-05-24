let apiLock = false;
function init() 
{
    callpfApi("lcmd")
}



function deleteFirstRow(tableId) {
    let table = document.getElementById(tableId);
    if (table && table.rows.length > 1) {
        table.deleteRow(1);
    }
}

function callpfApi(par) 
{
    
    if (apiLock) {
        alert("API is busy. Please wait.");
        return;
    }
    document.getElementById("span_"+par).innerHTML = "Processing..."+par;
    let url = "http://127.0.0.1:5000/pfService?par=" + par;
    let data = getFormData();
    //alert(JSON.stringify(data));
    data['par'] = par;
    getDataPost(url, par, data, load_callpfApi);
}

function load_callpfApi(par, data, tm) {
    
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


