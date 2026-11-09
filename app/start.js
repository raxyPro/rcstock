function getData() 
{

    fetch('http://localhost:5000/getfodata')
      .then(response => response.text())
      .then(data => {
        let result = document.getElementById('div_data_1');
        result.innerHTML = '';
        result.innerHTML = data;
      });
}

function getOpenPos(param)
{
    
    fetch('http://localhost:5000/getOpenPos?ac='+param)
      .then(response => response.text())
      .then(data => {
        let result = document.getElementById('div_data_'+param);
        result.innerHTML = '';
        alert(data);
        result.innerHTML = data;
      });
}

function getOptionChain()
{
    param = document.getElementById('selfostk').value;
    alert(param);
    fetch('http://localhost:5000/getOption?stcode='+param)
      .then(response => response.text())
      .then(data => {
        let result = document.getElementById('div_oc');
        result.innerHTML = '';
        alert(data);
        result.innerHTML = data;
      });
}