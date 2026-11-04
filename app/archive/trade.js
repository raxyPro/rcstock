async function getText(url,func1) {
    //alert("hi");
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


async function getJson(url,func1) {
    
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


