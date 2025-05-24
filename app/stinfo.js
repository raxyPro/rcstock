function setSearch() {
    const table = document.getElementById("tblstock");
    const thead = table.querySelector("thead");

    const searchRow = document.createElement("tr");

    // searchRow.innerHTML = `
    //     <th></th>
    //     <th><input type="text" id="searchNcode" placeholder="Search by Code" style="width: 100px;"></th>
    //     <th><input type="text" id="searchBcode" placeholder="Search by bcode" style="width: 100px;"></th>
    //     <th><input type="text" id="searchSname" placeholder="Search by sname" style="width: 100px;"></th>
    //     <th><input type="text" id="searchSind" placeholder="Search by sind" style="width: 100px;"></th>
    //     <th><input type="text" id="searchIcode" placeholder="Search by icode" style="width: 100px;"></th>
    //     <th><input type="text" id="searchIname" placeholder="Search by iname" style="width: 100px;"></th>
    // `;

    // thead.insertBefore(searchRow, thead.firstChild);

    const searchInput = document.getElementById("searchInput");
    const tbody = table.querySelector("tbody");

    searchInput.addEventListener("input", function () {
        const searchTerm = this.value.toLowerCase();
        const rows = tbody.querySelectorAll("tr");

        rows.forEach(row => {
            const stockName = row.querySelector("td:nth-child(4)").textContent.toLowerCase();
            if (stockName.includes(searchTerm)) {
                row.style.display = "";
            } else {
                row.style.display = "none";
            }
        });
    });
}
