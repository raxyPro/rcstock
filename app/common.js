

async function getDataPost(url, par, pardata, func1) {
    if (apiLock) {
        console.warn("API call in progress, skipping duplicate call.");
        return;
    }

    apiLock = true;

    try {
        const startTime = Date.now();

        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(pardata)
        });

        const data = await response.text();

        const endTime = Date.now();
        const tm = ((endTime - startTime) / 1000).toFixed(2);

        func1(par, data, tm); // Call func1 with the required parameters
        

    } catch (error) {
        console.error('Fetch error:', error);
    } finally {
        apiLock = false; // Ensure apiLock is released
    }
}


function getFormData() {
    const formData = {};


    // Get all input, select, and textarea elements
    document.querySelectorAll("input, select, textarea").forEach(element => {
        if (element.type === "checkbox") {
            formData[element.name] = element.checked; // Store boolean value for checkboxes
        } else if (element.type === "radio") {
            if (element.checked) {
                formData[element.name] = element.value;
            }
        } else {
            formData[element.name] = element.value;
        }
    });

    console.log(formData); // Log collected data
    document.getElementById("txtin").innerText = JSON.stringify(formData, null, 2);
    return formData;
}
// this get method
async function getDataGet(url, par, func1) {
    try {
        const startTime = Date.now();
        const response = await fetch(url, { mode: 'no-cors' });

        if (!response.ok) {
            throw new Error(`Network response was not ok (status: ${response.status})`);
        }

        const data = await response.text();
        const endTime = Date.now();
        const tm = ((endTime - startTime) / 1000).toFixed(2);
        alert(`${startTime}, ${endTime}!  ${tm}.`);
        func1(par, data, tm);
        return data;
    } catch (error) {
        console.error('There was a problem with the fetch operation:', error);
        throw error; // Re-throw the error so that the caller can handle it
    }
}



function fillExpDates() {
    const sym1 = [
        {
            "name": "Nifty 50",
            "code": "NIFTY",
            "exp_dates": ["17-Apr-25", "24-Apr-25", "29-May-25", "26-Jun-25", "31-Jul-25", "28-Aug-25", "25-Sep-25", "30-Oct-25", "27-Nov-25", "24-Dec-25"]
        },
        {
            "name": "Bank Nifty",
            "code": "CNXBAN",
            "exp_dates": ["24-Apr-25", "29-May-25", "26-Jun-25"]
        },
        {
            "name": "Nifty Fin",
            "code": "NIFFIN",
            "exp_dates": ["24-Apr-25", "29-May-25"]
        }]
    //alert("hi")

    const selectedSymbol = document.getElementById("sel_sym").value;
    const symbol = sym1.find(sym => sym.code === selectedSymbol);
    //alert(symbol.code + " " + symbol.exp_dates)
    if (symbol) {
        const selectElement = document.getElementById("sel_exp_dt");
        selectElement.innerHTML = ""; // Clear existing options

        symbol.exp_dates.forEach(date => {
            const option = document.createElement("option");
            option.value = date;
            option.text = date;
            selectElement.appendChild(option);
        });
    }


}