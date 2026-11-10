async function callOptionReport(ar) {
    try {
        url='http://localhost:5000/OptionReport?rep=' + ar;
        alert(url)
        const response = await fetch(url);

        if (!response.ok) {
            throw new Error(`Network response was not ok (status: ${response.status})`);
        }

        const data = await response.text(); // Assuming the server response is in JSON
        document.getElementById('p_repname').innerHTML = ar;
        document.getElementById('p_repdata').innerHTML = data;
        
    } catch (error) {
        console.error('There was a problem with the fetch operation:', error);
        document.getElementById('p_repdata').textContent = 'Error: ' + error.message; // textContent is safer for error messages
        throw error; // Re-throw the error so that the caller can handle it
    }
}

async function getData(url,func1) {
    try {
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error(`Network response was not ok (status: ${response.status})`);
        }
        const data = await response.json();

        func1(data);
        
        return data;
    } catch (error) {
        console.error('There was a problem with the fetch operation:', error);
        throw error; // Re-throw the error so that the caller can handle it
    }
}

async function getText(url,func1) {
    try {
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error(`Network response was not ok (status: ${response.status})`);
        }
        const data = await response.text();

        func1(data);
        
        return data;
    } catch (error) {
        console.error('There was a problem with the fetch operation:', error);
        throw error; // Re-throw the error so that the caller can handle it
    }
}

async function callOptionChain(ar) {
    try {

        par = ar[0];
        alert(par);
        param = par;

        if (par == 'SOR') {
            document.getElementById('p_resp').innerHTML = 'Please select a valid option.';
            return
        }
        if (par == 'OC') {
            param = param + '&ncode=' + ar[1];
            //alert(par);
        }
        const response = await fetch('http://localhost:5000/OptionReport?rep=' + param);
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }

        //console.log(data);
        switch (par) {
            case 'FOL':
                {
                    //alert('FOL');
                    const data = await response.json(); // Assuming the server response is in JSON
                    const selectFO = document.getElementById('selFO');
                    // Clear any existing options (optional)
                    selectFO.innerHTML = '';
                    //alert(data);
                    // Loop through the JSON data
                    data.forEach(item => {
                        // Assuming each item has a 'Symbol' field
                        const option = document.createElement('option');
                        option.value = item.ncode;  // Set the option value
                        option.textContent = item.ncode;  // Set the text to display

                        // Add the option to the select element
                        selectFO.appendChild(option);
                    });
                    break;
                }
            case 'OC':
                {
                    //alert('OC');
                    const data = await response.json(); // Assuming the server response is in JSON
                    const data_si = document.getElementById('data_si');
                    const data_ce = document.getElementById('data_ce');
                    const data_pe = document.getElementById('data_pe');

                    //alert(data);

                    const si = data.stock_info;
                    const oc = data.call_data;
                    const oc1 = data.put_data;

                    data_si.innerHTML = si;
                    data_ce.innerHTML = oc;
                    data_pe.innerHTML = oc1;
                    break;
                }


            default:
                {
                    const data = await response.text(); // Assuming the server response is in JSON
                    document.getElementById('p_resp').innerHTML = data;
                }
        }


    } catch (error) {
        console.error('There was a problem with the fetch operation:', error);
        document.getElementById('p_resp').textContent = 'Error: ' + error.message; // textContent is safer for error messages
        throw error; // Re-throw the error so that the caller can handle it
    }
}

//load FO Stocks
//load FO Expiries
//load Nifty Expiries

/*
var ar = ['TCS', 'RELIANCE', 'INFY'];
ar.forEach(fun1);
function fun1(value, index, array) {
    var option = document.createElement("option");
    option.text = value;
    option.value = value;
    var select = document.getElementById("selFO");
    select.appendChild(option);
}*/

// var ar = ['2024-09-26','2024-10-31', '2024-11-28', '2024-12-26'];
// ar.forEach(fun2);
// function fun2(value, index, array) {
//     var option = document.createElement("option");
//     option.text = value;
//     option.value = value;
//     var select = document.getElementById("selexpdt");
//     select.appendChild(option);
// }
// //var ar = ['2024-10-10', '2024-10-09', '2024-10-08'];
// var ar = ['2024-09-25','2024-09-26', '2024-10-01', '2024-10-03', '2024-10-04', '2024-10-07', '2024-10-08', '2024-10-09', '2024-10-11', '2024-10-14', '2024-10-15'];                
// ar.forEach(fun3);
// function fun3(value, index, array) {
//     var option = document.createElement("option");
//     option.text = value;
//     option.value = value;
//     var select = document.getElementById("selbhavdt");
//     select.appendChild(option);
// }
//}

