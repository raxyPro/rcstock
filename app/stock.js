function doStockMaster() 
{
    //alert("hi")
    param=document.getElementById('selgrp').value;
    //alert(param
    fetch('http://localhost:5000/stockMaster?grp='+param)
      .then(response => response.text())
      .then(data => {
        let div_id = document.getElementById('stkData');
        div_id.innerHTML = '';
        div_id.innerHTML = data;
      });
}

function getOptionChain()
{
    //alert("hi")
    param=document.getElementById('selocstk').value;
    //alert(param
    fetch('http://localhost:5000/getOptionChain?ncode='+param)
      .then(response => response.text())
      .then(data => 
        {
          //alert(data);
          let div_id = document.getElementById('ocData');
          div_id.innerHTML = '';
          div_id.innerHTML = data;        
        });
}
